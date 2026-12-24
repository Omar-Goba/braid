### GLOBAL IMPORTS ###
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from sys import stderr, stdout
from functools import partial
from threading import Event


### LOCAL IMPORTS ###
from braid.agent import (
    worker,
    loop,
    Agent,
    SessionCapabilities,
    CancellationCheck,
    TurnCapabilities,
    AgentInvocation,
    AgentError,
    WorkerHandle,
    WorkerLauncher,
)
from braid.terminal import (
    TerminalError,
    TerminalAssets,
    InterruptConsumer,
    input as keyboard,
    output,
    screen,
)
from braid.fp import result, Result, Ok, Step, Done, Bounce, trampoline
from braid.session import commands, Command, ControlCommand, Submit
from braid.conversation import Role, State, state as history
from braid.startup import Resources, bootstrap as startup
from braid.tools import execution
from braid.llm import request

HELP_MESSAGE = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"
MAX_WORKER_THREADS = 1
SHUTDOWN_TIMEOUT = 5.0


def main_loop(
    consume_interrupt: InterruptConsumer,
    launch_worker: WorkerLauncher,
    state: State,
    terminal_assets: TerminalAssets,
    agent: Agent,
) -> Result[None, TerminalError]:
    """
    Main Loop FSM:

           quit / Ctrl-C          prompt                started
        DONE ◄────────── IDLE ───────────────────► SUBMIT ──────► BUSY
                          ▲                          │             │
                          ├─ Ctrl-C / launch error ──┘             │
                          ├─ Result ready ─────────────────────────┤
                          │                                        │ Ctrl-C while
                          │                                        ▼ pending
                          └─ Discard result ────────────────── CANCELLING
      Args:
          consume_interrupt (InterruptConsumer): Check for and clear a pending
              interrupt while reading input, before submission, and after
              each worker poll.
          state (State): The current state of the conversation.
          terminal_assets (TerminalAssets): The assets needed for rendering the terminal.
          agent (Agent): The agent function that handles the conversation with the LLM.
      Returns:
          Result[None, TerminalError]: None on quit or interruption in idle,
              or a terminal error.
    """
    ### initialize the status message ###
    throbber = terminal_assets.throbber
    timeout = throbber.interval / 1000

    def _idle(
        current_state: State, current_status: str
    ) -> Step[Result[None, TerminalError]]:
        """
        This function handles the idle state of the application, where it waits for user
        input. It renders the current state of the conversation and reads user input.
        It checks for special commands (help, quit, ignore) and transitions to the
        appropriate state based on the user input. If the user submits a prompt, it
        transitions to the submit state to handle the prompt.
        Args:
            current_state (State): The current state of the conversation.
            current_status (str): The current status message to display.
        Returns:
            Step[Result[None, TerminalError]]: A Step object that either continues the
                idle state, transitions to the submit state, or returns an error.
        """
        ### prepare a useful partial ###
        redraw = partial(
            output.render_frame,
            terminal_assets=terminal_assets,
            cur_state=current_state,
            status=current_status,
        )
        ### read an editable input without scrolling the conversation ###
        input_result = keyboard.read_input(redraw, consume_interrupt)

        ### handle the result of the input read ###
        if not result.is_ok(input_result):
            return Done(input_result)
        user_input = input_result.value

        ### parse and check for special commands ###
        parsed_command: Command = commands.parse_command(user_input)
        match parsed_command:
            case ControlCommand.Quit:
                return Done(Ok(None))
            case ControlCommand.Help:
                return Bounce(lambda: _idle(current_state, HELP_MESSAGE))
            case ControlCommand.Ignore:
                return Bounce(lambda: _idle(current_state, ""))
            case Submit(prompt=prompt):
                return Bounce(lambda: _submit(current_state, prompt))

    def _submit(
        current_state: State, user_input: str
    ) -> Step[Result[None, TerminalError]]:
        """
        Return to idle if an interrupt is pending when submission begins.
        Otherwise, display the prompt and start the agent in a background thread.
        Args:
            current_state (State): The current state of the conversation.
            user_input (str): The user's input to be sent to the LLM.
        Returns:
            Step[Result[None, TerminalError]]: Return to idle on interruption or
                launch failure, finish on a render error, or enter the busy state.
        """
        ### capture an interruption asap and go back to idle ###
        if consume_interrupt():
            return Bounce(lambda: _idle(current_state, ""))

        ### capture the user input in the conversation history ###
        display_state = history.append_message(
            current_state,
            user_input,
            Role.USER,
        )

        ### create a cancellation event for the LLM request ###
        cancellation_event = Event()

        ### prepare the throbber ###
        animate = output.make_animator(
            terminal_assets,
            display_state,
        )
        drawn = animate()
        if not result.is_ok(drawn):
            return Done(drawn)

        ### create the agent invocation thunk ###
        is_cancelled: CancellationCheck = cancellation_event.is_set
        turn_capabilities = TurnCapabilities(is_cancelled=is_cancelled)
        agent_invocation: AgentInvocation = partial(
            agent,
            turn_capabilities,
            current_state,
            user_input,
        )

        ### run the model call without letting the worker write to the terminal ###
        handle_result = launch_worker(agent_invocation, cancellation_event.set)
        if not result.is_ok(handle_result):
            status = f"Error: {handle_result.error.message}"
            return Bounce(lambda: _idle(current_state, status))
        handle = handle_result.value

        ### transition to the response awaiting loop ###
        return Bounce(lambda: _busy(current_state, handle, animate))

    def _busy(
        current_state: State,
        handle: WorkerHandle[State, AgentError],
        animate: Callable[[], Result[int, TerminalError]],
    ) -> Step[Result[None, TerminalError]]:
        """
        Poll the worker and advance the throbber while waiting for a response.
        If an interrupt is pending after polling, request cancellation and
        return to idle or canceling with the original conversation even if a
        result is ready.
        Args:
            current_state (State): The current state of the conversation.
            handle (WorkerHandle): The handle to the worker thread that is processing
                                   the request.
            animate (Callable): Draw the next frame of the throbber.
        Returns:
            Step[Result[None, TerminalError]]: Stay busy on timeout, return to
                idle on interruption or a worker outcome, or finish on a terminal error.
        """
        ### poll the results if ready ###
        outcome = handle.poll(timeout)

        ### check for interruptions ###
        if consume_interrupt():
            if outcome is None:
                handle.cancel()
                return Bounce(lambda: _cancelling(current_state, handle, animate))
            return Bounce(lambda: _idle(current_state, ""))

        if outcome is None:
            animate_result = animate()

            if not result.is_ok(animate_result):
                return Done(animate_result)

            return Bounce(lambda: _busy(current_state, handle, animate))

        if not result.is_ok(outcome):
            return Bounce(
                lambda: _idle(
                    current_state,
                    f"Error: {outcome.error.message}",
                )
            )

        return Bounce(lambda: _idle(outcome.value, ""))

    def _cancelling(
        current_state: State,
        handle: WorkerHandle[State, AgentError],
        animate: Callable[[], Result[int, TerminalError]],
    ) -> Step[Result[None, TerminalError]]:
        """
        Poll the worker and advance the throbber while waiting for a response.
        If an interrupt is pending after polling, return to idle or canceling with the
        original conversation even if a result is ready.
        Args:
            current_state (State): The current state of the conversation.
            handle (WorkerHandle): The handle to the worker thread that is processing
                                   the request.
            animate (Callable): Draw the next frame of the throbber.
        Returns:
            Step[Result[None, TerminalError]]: Stay busy on timeout, return to
                idle on interruption or a worker outcome, or finish on a terminal error.
        """
        ### poll the results if ready ###
        outcome = handle.poll(timeout)

        ### consume any repeated interrupts ###
        _ = consume_interrupt()

        ### if outcome is still pending animate ###
        if outcome is None:
            animate_result = animate()

            if not result.is_ok(animate_result):
                return Done(animate_result)

            return Bounce(lambda: _cancelling(current_state, handle, animate))

        return Bounce(lambda: _idle(current_state, ""))

    return trampoline.run(_idle(state, ""))


def run_session(resources: Resources) -> Result[None, TerminalError | AgentError]:
    """
    This function runs the interactive CLI session. It sets up the executor context,
    composes the agent and tools, and runs the terminal loop. It handles any errors that
    occur during these operations and returns a Result object indicating success or
    failure.
    Args:
        resources (Resources): The resources needed for the session, including state and
            terminal assets.
    Returns:
        Result[None, TerminalError]: A Result object indicating success (Ok) or failure
            (Err) with a TerminalError.
    """
    ### introduce the executor context ###
    with ThreadPoolExecutor(max_workers=MAX_WORKER_THREADS) as executor:
        ### compose the agent and tools ###
        session_capabilities = SessionCapabilities(
            request_reply=partial(
                request.request_reply,
                resources.tools,
                resources.client,
            ),
            execute_tools=partial(
                execution.run_tool_calls_for_llm,
                executor,
                resources.tools,
            ),
        )
        agent: Agent = loop.make_agent(session_capabilities)

        def run_terminal(
            launch_worker: WorkerLauncher,
        ) -> Result[None, TerminalError]:
            """"""
            ### partial the main loop with the current state and terminal assets ###
            run_chat = partial(
                main_loop,
                launch_worker=launch_worker,
                state=resources.state,
                terminal_assets=resources.assets.terminal_assets,
                agent=agent,
            )
            ### run the terminal loop and return its result ###
            return screen.with_alternate_screen(
                lambda: keyboard.with_interrupts(run_chat)
            )

        ### run the terminal loop with a worker thread ###
        return worker.with_worker(run_terminal, timeout=SHUTDOWN_TIMEOUT)


def main() -> int:
    """Run the interactive CLI and return its exit code."""
    ### bootstrap the application ###
    startup_results = startup.bootstrap()
    if not result.is_ok(startup_results):
        error = startup_results.error
        print(f"Startup failed: {error.message}", file=stderr)
        return 1
    resources = startup_results.value

    ### check for interactive terminal ###
    if not stdout.isatty():
        print("Braid requires an interactive terminal.", file=stderr)
        return 1

    ### run the session ###
    session_result = run_session(resources)

    ### handle the result ###
    if not result.is_ok(session_result):
        print(f"Session failed: {session_result.error.message}", file=stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

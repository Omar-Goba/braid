### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from sys import stderr, stdout
from functools import partial
from threading import Event

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.agent import (
    worker,
    loop,
    Agent,
    SessionCapabilities,
    CancellationCheck,
    TurnCapabilities,
    ToolsCapability,
    AgentInvocation,
    AgentError,
    WorkerHandle,
    WorkerLauncher,
)
from braid.agent.capabilities import ToolsCapabilityFactory
from braid.terminal import (
    TerminalError,
    TerminalAssets,
    InterruptConsumer,
    input as keyboard,
    output,
    screen,
    layout,
)
from braid.permissions import (
    middleware,
    approval,
    ApprovalChannel,
    ApprovalRequest,
    DecisionCapability,
)
from braid.fp import result, Result, Ok, Step, Done, Bounce, trampoline
from braid.session import commands, Command, ControlCommand, Submit
from braid.conversation import Role, State, state as history
from braid.startup import Resources, bootstrap as startup
from braid.tools import execution
from braid.llm import request

from braid.permissions import PermissionMatrix, Permission
from braid.tools.model import ToolRunner

### ~~~ STATE MANAGEMENT ~~~ ###
HELP_MESSAGE = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"
MAX_WORKER_THREADS = 1
SHUTDOWN_TIMEOUT = 5.0

### ~~~ TMP ~~~ ###
permission_matrix: PermissionMatrix = {
    "get_current_time": Permission.ALLOW,
    "list_directory": Permission.ALLOW,
    "read_file": Permission.ASK,
    "git_diff": Permission.DENY,
}
### ~~~ TMP ~~~ ###


### ~~~ FUNCTIONS ~~~ ###
def _handle_approval(
    request: ApprovalRequest,
    display_state: State,
    terminal_assets: TerminalAssets,
    consume_interrupt: InterruptConsumer,
) -> Result[None, TerminalError]:
    """
    Handle an approval request by formatting the prompt, rendering the frame, and
    reading the user's decision. The function constructs a redraw partial to update
    the terminal display while waiting for user input. It then responds to the
    approval request based on the user's decision or a default value if the user
    does not provide input.
    Args:
        request (ApprovalRequest): The approval request to handle.
        display_state (State): The current state of the conversation to display.
        terminal_assets (TerminalAssets): The assets used in the terminal.
        consume_interrupt (InterruptConsumer): A callable that checks for a pending
            interrupt and clears it before each poll.
    Returns:
        Result[None, TerminalError]: Ok(None) if the approval request is handled
            successfully, or a TerminalError if there is an error during rendering
            or user input.
    """
    ### Format the approval prompt ###
    formatted_prompt = layout.format_approval_prompt(request.tool_call)

    ### Construct a redraw partial, similarly to _idle ###
    redraw = partial(
        output.render_frame,
        terminal_assets=terminal_assets,
        cur_state=display_state,
        status=formatted_prompt,
    )

    ### Read the user's decision ###
    user_decision_result = keyboard.read_approval(redraw, consume_interrupt)

    ### Respond to the request ###
    decision: bool = result.unwrap_or(user_decision_result, False)
    response = result.then(
        user_decision_result,
        Ok(request.respond(decision)),
    )

    return response


def make_tools_capability(
    executor: ThreadPoolExecutor,
    matrix: PermissionMatrix,
    runner: ToolRunner,
    decide: DecisionCapability,
) -> ToolsCapability:
    """"""
    guarded_runner = middleware.with_permissions(matrix, decide, runner)
    return partial(execution.run_tool_calls_for_llm, executor, guarded_runner)


def main_loop(
    consume_interrupt: InterruptConsumer,
    launch_worker: WorkerLauncher,
    state: State,
    terminal_assets: TerminalAssets,
    agent: Agent,
) -> Result[None, TerminalError]:
    """Run the terminal state machine for one session.

    Only a successful, uninterrupted turn replaces the conversation. A launch
    failure or a worker error returns to idle with a status message.

       quit / Ctrl-C          prompt                started
        DONE ◄────────── IDLE ───────────────────► SUBMIT ──────► BUSY
                          ▲                          │             │
                          ├─ Ctrl-C / launch error ──┘             │
                          ├─ Result ready ─────────────────────────┤
                          │                                        │ Ctrl-C while
                          │                                        ▼ pending
                          └─ Discard result ────────────────── CANCELLING

    Args:
        consume_interrupt: Report and clear a pending Ctrl-C.
        launch_worker: Start a prepared turn and register it for session cleanup.
        state: Initial conversation for the session.
        terminal_assets: Banner, prompt markers and throbber settings.
        agent: Agent with this session's model and tool capabilities bound.

    Returns:
        Ok(None) on quit, end of input or an idle interrupt. A terminal failure
        ends the loop with an Err containing the terminal error.
    """
    ### initialize the status message ###
    throbber = terminal_assets.throbber
    timeout = throbber.interval / 1000

    def _idle(
        current_state: State, current_status: str
    ) -> Step[Result[None, TerminalError]]:
        """Read a command or prompt while showing the current conversation.

        Args:
            current_state: Last committed conversation.
            current_status: Help text or an error to show above the prompt.

        Returns:
            A step that stays idle, submits a prompt, exits successfully or
            reports a terminal error.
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
        """Display a provisional prompt and launch one cancellable turn.

        Each submission gets its own cancellation event. The agent receives the
        committed conversation and the prompt separately.

        Args:
            current_state: Conversation before submission.
            user_input: Original prompt text.

        Returns:
            A step that enters busy, returns to idle on interruption or launch
            failure, or ends the loop on a rendering error.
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
        approval_channel: ApprovalChannel = approval.make_approval_channel()

        ### prepare the throbber ###
        animate = output.make_animator(
            terminal_assets,
            display_state,
        )
        drawn = animate()
        if not result.is_ok(drawn):
            return Done(drawn)

        ### prepare the handler for approval requests ###
        handle_approval = partial(
            _handle_approval,
            display_state=display_state,
            terminal_assets=terminal_assets,
            consume_interrupt=consume_interrupt,
        )

        ### functions to abuse closure ###
        def on_pending() -> Result[None, TerminalError]:
            """"""
            ### run the request for approval ###
            request = approval_channel.poll_approval()

            ### create a routine for both cases and run it ###
            routine = animate if request is None else partial(handle_approval, request)
            routine_result = routine()

            ### homenise the result ###
            homogenized_result = result.then(
                routine_result,
                Ok(None),
            )

            return homogenized_result

        def request_cancellation() -> None:
            cancellation_event.set()
            approval_channel.close()

        ### create the agent invocation thunk ###
        is_cancelled: CancellationCheck = cancellation_event.is_set
        turn_capabilities = TurnCapabilities(
            is_cancelled=is_cancelled,
            decide=approval_channel.decide,
        )
        agent_invocation: AgentInvocation = partial(
            agent,
            turn_capabilities,
            current_state,
            user_input,
        )

        ### run the model call without letting the worker write to the terminal ###
        handle_result = launch_worker(agent_invocation, request_cancellation)
        if not result.is_ok(handle_result):
            status = f"Error: {handle_result.error.message}"
            return Bounce(lambda: _idle(current_state, status))
        handle = handle_result.value

        ### transition to the response awaiting loop ###
        return Bounce(lambda: _busy(current_state, handle, on_pending, animate))

    def _busy(
        current_state: State,
        handle: WorkerHandle[State, AgentError],
        on_pending: Callable[[], Result[None, TerminalError]],
        animate: Callable[[], Result[int, TerminalError]],
    ) -> Step[Result[None, TerminalError]]:
        """Poll for an outcome and give a pending interrupt priority.

        An interrupt discards an outcome already received. If the turn is still
        pending, request cancellation and wait for its outcome in cancelling.

        Args:
            current_state: Conversation before this turn.
            handle: Operations for polling and cancelling the current worker.
            animate: Draw the next frame while waiting.

        Returns:
            A step that continues polling, waits for cancellation, returns to
            idle with the appropriate conversation, or reports a rendering error.
        """
        ### poll the results if ready ###
        outcome = handle.poll(timeout)

        ### check for interruptions ###
        if consume_interrupt():
            if outcome is None:
                handle.cancel()
                return Bounce(lambda: _cancelling(current_state, handle, animate))
            return Bounce(lambda: _idle(current_state, ""))

        ### here we are just waiting ###
        if outcome is None:
            homogenized_result = on_pending()
            if not result.is_ok(homogenized_result):
                return Done(homogenized_result)

            return Bounce(lambda: _busy(current_state, handle, on_pending, animate))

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
        """Wait for the cancelled turn to finish and discard its outcome.

        Consume repeated interrupts while waiting. Each timeout advances the
        throbber. Polling continues until an outcome arrives or rendering fails.

        Args:
            current_state: Conversation to restore when the turn finishes.
            handle: Worker that has already received a cancellation request.
            animate: Draw the next frame while waiting.

        Returns:
            A step that keeps waiting, returns to idle with the original
            conversation, or ends the loop on a rendering error.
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
    """Run one chat session with a shared tool executor and a turn launcher.

    Restore the terminal before attempting worker cleanup. The worker join
    has a timeout. Exiting the executor can still wait for outstanding tools.

    Args:
        resources: Initial state, client, assets and tools assembled at startup.

    Returns:
        Ok(None) on normal exit, a TerminalError on terminal failure, or an
        AgentError if the last worker fails to stop in time. A shutdown
        timeout takes priority when both operations return errors.
    """

    def _build_session_capabilities(
        executor: ThreadPoolExecutor,
    ) -> SessionCapabilities:
        """
        helper method to build the session capabilities with the executor and tools
        Args:
            executor: ThreadPoolExecutor to run tool calls concurrently.
        Returns:
            SessionCapabilities: A dataclass containing the request_reply and
            execute_tools functions.
        """
        ### build the request reply ###
        request_reply = partial(
            request.request_reply,
            resources.tools,
            resources.client,
        )

        ### build the tool execution ###
        tool_runner = partial(
            execution.run_tool_call_for_llm,
            resources.tools,
        )
        tools_factory: ToolsCapabilityFactory = partial(
            make_tools_capability,
            executor,
            permission_matrix,
            tool_runner,
        )
        return SessionCapabilities(
            request_reply=request_reply,
            tools_factory=tools_factory,
        )

    ### introduce the executor context ###
    with ThreadPoolExecutor(max_workers=MAX_WORKER_THREADS) as executor:
        ### compose the agent and tools ###
        session_capabilities = _build_session_capabilities(executor)
        agent: Agent = loop.make_agent(session_capabilities)

        def run_terminal(
            launch_worker: WorkerLauncher,
        ) -> Result[None, TerminalError]:
            """Run the chat loop on the alternate screen with temporary SIGINT handling.

            Args:
                launch_worker: Session launcher to bind to the chat loop.

            Returns:
                The terminal loop's result, or an error entering or restoring the screen.
            """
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

### GLOBAL IMPORTS ###
from concurrent.futures import ThreadPoolExecutor
from sys import stderr, stdout
from functools import partial
from threading import Event
from queue import Empty


### LOCAL IMPORTS ###
from braid.terminal import TerminalError, input as keyboard, output, screen
from braid.startup import Resources, bootstrap as startup
from braid.conversation import Role, State, state as history
from braid.fp import result, Result, Ok, Step, Done, Bounce, trampoline
from braid.agent import (
    worker,
    loop,
    Agent,
    ReplyCapability,
    ToolsCapability,
    SessionCapabilities,
    CancellationCheck,
    TurnCapabilities,
    AgentInvocation,
)
from braid.session import commands, Command, ControlCommand, Submit
from braid.terminal import TerminalAssets
from braid.tools import execution
from braid.llm import request

HELP_MESSAGE = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"


def main_loop(
    state: State,
    terminal_assets: TerminalAssets,
    agent: Agent,
) -> Result[None, TerminalError]:
    """
    Main loop of the application.
    1. Read user input
    2. Check for special commands (help, exit, quit)
    3. Make the call to the LLM
    4. Handle the result
    Args:
        state (State): The current state of the conversation.
        terminal_assets (TerminalAssets): The assets needed for rendering the terminal.
        agent (Agent): The agent function that handles the conversation with the LLM.
    Returns:
        Result[int, TerminalError]: Exit code or a terminal error.
    """
    ### initialize the status message ###
    throbber = terminal_assets.throbber

    def _idle(
        current_state: State, current_status: str
    ) -> Step[Result[None, TerminalError]]:
        """"""
        ### prepare a useful partial ###
        redraw = partial(
            output.render_frame,
            terminal_assets=terminal_assets,
            cur_state=current_state,
            status=current_status,
        )
        ### read an editable input without scrolling the conversation ###
        input_result = keyboard.read_input(redraw)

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
                return Bounce(lambda: _busy(current_state, prompt))

    def _busy(
        current_state: State, user_input: str
    ) -> Step[Result[None, TerminalError]]:
        """"""
        ### capture the user input in the conversation history ###
        display_state = history.append_message(
            current_state,
            user_input,
            Role.USER,
        )

        ### prepare the throbber ###
        frame_index = 0
        render_pending = partial(
            output.render_frame,
            "",
            0,
            0,
            terminal_assets=terminal_assets,
            cur_state=display_state,
        )
        drawn = render_pending(status=throbber.frames[frame_index])
        if not result.is_ok(drawn):
            return Done(drawn)

        ### create the agent invocation thunk ###
        cancellation_event = Event()
        is_cancelled: CancellationCheck = cancellation_event.is_set
        turn_capabilities = TurnCapabilities(is_cancelled=is_cancelled)
        agent_invocation: AgentInvocation = partial(
            agent,
            turn_capabilities,
            current_state,
            user_input,
        )

        ### run the model call without letting the worker write to the terminal ###
        request_result = worker.start_turn(agent_invocation=agent_invocation)
        if not result.is_ok(request_result):
            status = f"Error: {request_result.error.message}"
            return Bounce(lambda: _idle(current_state, status))
        responses = request_result.value

        def _await_response(frame_index: int) -> Step[Result[None, TerminalError]]:
            """"""
            try:
                ### attempt to get the results ###
                outcome = responses.get(timeout=throbber.interval / 1000)

                ### if we are not ok go back to idle with a status message ###
                if not result.is_ok(outcome):
                    return Bounce(
                        lambda: _idle(
                            current_state,
                            f"Error: {outcome.error.message}",
                        )
                    )

                ### if we are ok go back to idle with the new state ###
                new_state = outcome.value
                return Bounce(lambda: _idle(new_state, ""))
            except Empty:
                ### if we timed out, update the throbber and redraw the frame ###
                frame_index = (frame_index + 1) % len(throbber.frames)
                drawn = render_pending(status=throbber.frames[frame_index])

                ### if for whatever reason we failed to draw, exit ###
                if not result.is_ok(drawn):
                    return Done(drawn)

                ### continue waiting for the response ###
                return Bounce(lambda: _await_response(frame_index))

        ### transition to the response awaiting loop ###
        return Bounce(lambda: _await_response(frame_index))

    return trampoline.run(_idle(state, ""))


def run_session(resources: Resources) -> Result[None, TerminalError]:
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
    with ThreadPoolExecutor(max_workers=1) as executor:
        ### compose the agent and tools ###
        request_reply: ReplyCapability = partial(
            request.request_reply,
            resources.tools,
            resources.client,
        )
        execute_tools: ToolsCapability = partial(
            execution.run_tool_calls_for_llm,
            executor,
            resources.tools,
        )
        session_capabilities = SessionCapabilities(
            request_reply=request_reply,
            execute_tools=execute_tools,
        )
        agent: Agent = loop.make_agent(session_capabilities)

        ### partial the main loop with the current state and terminal assets ###
        run_chat = partial(
            main_loop,
            state=resources.state,
            terminal_assets=resources.assets.terminal_assets,
            agent=agent,
        )

        ### run the terminal loop and return its result ###
        return screen.with_alternate_screen(run_chat)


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
        print(f"Terminal failed: {session_result.error.message}", file=stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

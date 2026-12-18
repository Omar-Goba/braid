### GLOBAL IMPORTS ###
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from sys import stderr, stdout
from functools import partial
from queue import Empty


### LOCAL IMPORTS ###
from braid.terminal import TerminalError, input as keyboard, output, screen
from braid.startup import Resources, bootstrap as startup
from braid.conversation import Role, State, state as history
from braid.fp import result, Result, Ok
from braid.agent import worker, loop, Agent, ReplyCapability, ToolsCapability
from braid.terminal import TerminalAssets
from braid.tools import execution
from braid.llm import request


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
    status = ""

    ### the main loop baby ###
    while True:
        ### read an editable input without scrolling the conversation ###
        redraw = partial(
            output.render_frame,
            terminal_assets=terminal_assets,
            cur_state=state,
            status=status,
        )
        input_result = keyboard.read_input(redraw)
        if not result.is_ok(input_result):
            return input_result
        user_input = input_result.value
        if user_input is None:
            break
        status = ""

        ### check for special command ###
        if user_input.lower() in ["exit", "quit"]:
            break
        elif user_input.lower() in ["help", "?"]:
            status = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"
            continue
        elif not user_input.strip():
            continue

        ### clear the input and show the pending message ###
        display_state = history.append_message(state, user_input, Role.USER)
        throbber = terminal_assets.throbber
        frame_index = 0
        status = throbber.frames[frame_index]
        drawn = output.render_frame(
            "",
            0,
            0,
            terminal_assets=terminal_assets,
            cur_state=display_state,
            status=status,
        )
        if not result.is_ok(drawn):
            return drawn

        ### run the model call without letting the worker write to the terminal ###
        request_result = worker.start_turn(
            state=state,
            prompt=user_input,
            agent=agent,
        )
        if not result.is_ok(request_result):
            status = f"Error: {request_result.error.message}"
            continue
        responses = request_result.value

        ### animate until the model returns ###
        while True:
            try:
                outcome = responses.get(timeout=throbber.interval / 1000)
                break
            except Empty:
                frame_index = (frame_index + 1) % len(throbber.frames)
                status = throbber.frames[frame_index]
                drawn = output.render_frame(
                    "",
                    0,
                    0,
                    terminal_assets=terminal_assets,
                    cur_state=display_state,
                    status=status,
                )
                if not result.is_ok(drawn):
                    return drawn

        ### handle the result ###
        if not result.is_ok(outcome):
            error = outcome.error
            status = f"Error: {error.message}"
            continue
        state = outcome.value
        status = ""

    return Ok(None)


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
        reply_capability: ReplyCapability = partial(
            request.request_reply,
            resources.tools,
            resources.client,
        )
        tools_capability: ToolsCapability = partial(
            execution.run_tool_calls_for_llm,
            executor,
            resources.tools,
        )
        agent: Agent = loop.make_agent(reply_capability, tools_capability)

        ### partial the main loop with the current state and terminal assets ###
        run_chat = partial(
            main_loop,
            state=resources.state,
            terminal_assets=resources.assets.terminal_assets,
            agent=agent,
        )

        ### run the terminal loop and return its result ###
        return run_terminal(run_chat)


def run_terminal(
    run_chat: Callable[[], Result[None, TerminalError]],
) -> Result[None, TerminalError]:
    """
    This function runs the terminal session for the interactive CLI. It switches to the
    alternate screen, runs the main loop, and restores the normal screen upon completion
    or interruption. It handles any errors that occur during these operations and
    returns a Result object indicating success or failure.
    Args:
        run_chat (Callable[[], Result[None, TerminalError]]): A callable that runs the
            main loop of the application and returns a Result object indicating success
            or failure.
    Returns:
        Result[None, TerminalError]: A Result object indicating success (Ok) or failure
            (Err) with a TerminalError.
    Note:
        Due to limitations in the terminal error handling, this function will prioritize
        the terminal restore error over the main loop error if both occur.
    """
    ### switch to alternate screen ###
    screen_result = screen.use_alternate_screen()
    if not result.is_ok(screen_result):
        print(f"Terminal failed: {screen_result.error.message}", file=stderr)
        return screen_result

    ### run the main loop!! ###
    try:
        loop_result = run_chat()
    except KeyboardInterrupt:
        loop_result = Ok(None)
    finally:
        ### restore the normal screen ###
        restore_result = screen.restore_normal_screen()

    ### handle the result ###
    return result.bind(
        restore_result,
        lambda _: loop_result,
    )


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

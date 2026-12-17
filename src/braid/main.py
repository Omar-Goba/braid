### GLOBAL IMPORTS ###
from sys import stderr, stdout
from functools import partial
from openai import OpenAI
from queue import Empty


### LOCAL IMPORTS ###
from braid.terminal import TerminalError, input as keyboard, output, screen
from braid.conversation import State, Role, state as history
from braid.startup import Assets, bootstrap as startup
from braid.fp import result, Result, Ok
from braid.agent import worker
from braid.tools import Tool


def main_loop(
    state: State, tools: list[Tool], client: OpenAI, assets: Assets
) -> Result[int, TerminalError]:
    """
    Main loop of the application.
    1. Read user input
    2. Check for special commands (help, exit, quit)
    3. Make the call to the LLM
    4. Handle the result
    Args:
        state (State): The current state of the application.
        client (OpenAI): The OpenAI client for making LLM calls.
        assets (Assets): The assets used in the terminal.
        tools (list[Tool]): The list of available tools for the LLM.
    Returns:
        Result[int, TerminalError]: Exit code or a terminal error.
    """
    terminal_assets = assets.terminal_assets
    status = ""
    while True:
        ### 1. read an editable input without scrolling the conversation ###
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

        ### 2. check for special command ###
        if user_input.lower() in ["exit", "quit"]:
            break
        elif user_input.lower() in ["help", "?"]:
            status = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"
            continue
        elif not user_input.strip():
            continue

        ### 3. clear the input and show the pending message ###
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
        request_result = worker.start_request(state, tools, client, user_input)
        if not result.is_ok(request_result):
            status = f"Error: {request_result.error.message}"
            continue
        responses = request_result.value

        ### animate until the model returns ###
        while True:
            try:
                response = responses.get(timeout=throbber.interval / 1000)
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

        outcome = response

        ### 4. handle the result ###
        if not result.is_ok(outcome):
            error = outcome.error
            status = f"Error: {error.message}"
            continue
        state = outcome.value
        status = ""

    return Ok(0)


def main() -> int:
    """"""
    ### 1. bootstrap the application ###
    startup_results = startup.bootstrap()
    if not result.is_ok(startup_results):
        error = startup_results.error
        print(f"Startup failed: {error.message}", file=stderr)
        return 1
    state, client, assets, tools = startup_results.value

    ### 2. check for interactive terminal ###
    if not stdout.isatty():
        print("Braid requires an interactive terminal.", file=stderr)
        return 1

    ### 3. switch to alternate screen ###
    screen_result = screen.use_alternate_screen()
    if not result.is_ok(screen_result):
        print(f"Terminal failed: {screen_result.error.message}", file=stderr)
        return 1

    ### 4. run the main loop!! ###
    try:
        loop_result = main_loop(state, tools, client, assets)
    except KeyboardInterrupt:
        loop_result = Ok(0)
    finally:
        restore_result = screen.restore_normal_screen()

    ### 5. handle the result ###
    if not result.is_ok(restore_result):
        print(f"Terminal restore failed: {restore_result.error.message}", file=stderr)
        return 1
    if not result.is_ok(loop_result):
        print(f"Terminal failed: {loop_result.error.message}", file=stderr)
        return 1

    return loop_result.value


if __name__ == "__main__":
    main()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

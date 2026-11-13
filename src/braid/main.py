### GLOBAL IMPORTS ###
from sys import stderr, stdout


### LOCAL IMPORTS ###
from .effects import startup, terminal, llm
from .core import result, State
from .core.errors import TerminalError


def main_loop(state: State, client: llm.OpenAI, assets: startup.Assets) -> result.Result[int, TerminalError]:
    """
    Main loop of the application.
    1. Read user input
    2. Check for special commands (help, exit, quit)
    3. Make the call to the LLM
    4. Handle the result
    Args:
        state (State): The current state of the application.
        client (llm.OpenAI): The OpenAI client for making LLM calls.
        assets (startup.Assets): The assets used in the terminal.
    Returns:
        Result[int, TerminalError]: Exit code or a terminal error.
    """
    terminal_assets = assets.terminal_assets
    status = ""
    while True:
        ### redraw the screen when the input or terminal size changes ###
        last_draw = None
        max_scroll = 0

        def redraw(text: str, cursor: int, scroll_offset: int) -> result.Result[int, TerminalError]:
            """
            Draw the conversation and current input.
            Args:
                text (str): The current input text.
                cursor (int): The input cursor position.
                scroll_offset (int): Number of transcript rows to scroll up.
            Returns:
                Result[int, TerminalError]: Maximum scroll offset or a terminal error.
            Effect:
                Reads the terminal size and writes to the terminal.
            """
            nonlocal last_draw, max_scroll
            size_result = terminal.get_terminal_size()
            if not result.is_ok(size_result):
                return size_result
            terminal_size = size_result.value
            current_draw = (terminal_size, text, cursor, scroll_offset)
            if current_draw == last_draw:
                return result.Ok(max_scroll)
            buffer_result = terminal.build_buffer(terminal_size, terminal_assets, state, status=status)
            if not result.is_ok(buffer_result):
                return buffer_result
            buffer = buffer_result.value
            max_scroll = max(0, len(buffer.content_buffer) - (terminal_size[1] - len(buffer.user_prompt_buffer)))
            draw_result = terminal.draw_buffer(terminal_size, buffer, scroll_offset)
            if not result.is_ok(draw_result):
                return draw_result
            input_result = terminal.draw_input(terminal_size, terminal_assets.user_marker, text, cursor)
            if not result.is_ok(input_result):
                return input_result
            last_draw = current_draw
            return result.Ok(max_scroll)

        ### read an editable input without scrolling the conversation ###
        input_result = terminal.read_input(redraw)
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

        ### 3. make the call ###
        outcome = llm.call_llm(state, client, user_input)

        ### 4. handle the result ###
        if not result.is_ok(outcome):
            error = outcome.error
            status = f"Error: {error.message}"
            continue
        state = outcome.value

    return result.Ok(0)


def main() -> int:
    """"""
    ### 1. bootstrap the application ###
    startup_results = startup.bootstrap()
    if not result.is_ok(startup_results):
        error = startup_results.error
        print(f"Startup failed: {error.message}", file=stderr)
        return 1
    state, client, assets = startup_results.value

    if not stdout.isatty():
        print("Braid requires an interactive terminal.", file=stderr)
        return 1

    screen_result = terminal.use_alternate_screen()
    if not result.is_ok(screen_result):
        print(f"Terminal failed: {screen_result.error.message}", file=stderr)
        return 1
    try:
        loop_result = main_loop(state, client, assets)
    except KeyboardInterrupt:
        loop_result = result.Ok(0)
    finally:
        restore_result = terminal.restore_normal_screen()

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

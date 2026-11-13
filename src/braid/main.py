### GLOBAL IMPORTS ###
from sys import stderr, stdout


### LOCAL IMPORTS ###
from .effects import startup, terminal, llm
from .core import result, State


def main_loop(state: State, client: llm.OpenAI, assets: startup.Assets) -> int:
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
        int: Exit code of the application (0 for success, 1 for failure).
    """
    terminal_assets = assets.terminal_assets
    status = ""
    while True:
        ### draw the latest conversation and position the input cursor ###
        terminal_size = terminal.get_terminal_size()
        buffer = terminal.build_buffer(terminal_size, terminal_assets, state, status=status)
        terminal.draw_buffer(terminal_size, buffer)
        terminal.position_input_cursor(terminal_size, terminal_assets.user_marker)
        status = ""

        ### 1. read user input ###
        user_input = input()

        ### 2. check for special command ###
        if user_input.lower() in ["exit", "quit"]:
            break
        elif user_input.lower() in ["help", "?"]:
            status = "Available commands: help, exit, quit"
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

    return 0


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

    terminal.use_alternate_screen()
    try:
        return main_loop(state, client, assets)
    except (KeyboardInterrupt, EOFError):
        return 0
    finally:
        terminal.restore_normal_screen()


if __name__ == "__main__":
    main()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

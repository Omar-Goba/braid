### GLOBAL IMPORTS ###
# None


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
    while True:
        terminal_assets = assets.terminal_assets

        ### 1. read user input ###
        user_input = terminal.read_prompt(terminal_assets.user_marker)

        ### 2. check for special command ###
        if user_input.lower() in ["exit", "quit"]:
            terminal.display_status("Exiting the application...")
            break
        elif user_input.lower() in ["help", "?"]:
            terminal.display_status("Available commands: help, exit, quit")
            continue
        elif not user_input.strip():
            continue

        ### 3. make the call ###
        outcome = llm.call_llm(state, client, user_input)

        ### 4. handle the result ###
        if not result.is_ok(outcome):
            error = outcome.error
            terminal.display_error(f"Error: {error.message}")
            continue
        state = outcome.value
        terminal.display_output(terminal_assets.assistant_marker, state.message.content)

    return 0


def main() -> int:
    """"""
    ### 1. bootstrap the application ###
    startup_results = startup.bootstrap()
    if not result.is_ok(startup_results):
        error = startup_results.error
        terminal.display_error(f"Startup failed: {error.message}")
        return 1
    state, client, assets = startup_results.value
    terminal_assets = assets.terminal_assets

    terminal.enter_screen()
    try:
        width, height = terminal.get_terminal_size()
        screen = terminal.build_screen(
            width=width,
            height=height,
            banner=terminal_assets.banner,
            prompt_marker=terminal_assets.user_marker,
        )
        terminal.draw_screen(screen)
        terminal.position_input_cursor(
            width=width,
            height=height,
            prompt_marker=terminal_assets.user_marker,
        )

        input()

    except KeyboardInterrupt:
        terminal.display_status("KeyboardInterrupt received. Exiting...")
    finally:
        terminal.leave_screen()

    return 0


if __name__ == "__main__":
    main()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

### GLOBAL IMPORTS ###
from sys import stdout

### LOCAL IMPORTS ###
# None

### STATE MANAGEMENT ###
ESCAPE = "\x1b"


def enter_screen() -> None:
    """
    switch to the alternate screen buffer
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049h")
    stdout.flush()

    return None


def leave_screen() -> None:
    """
    switch back to the normal screen buffer
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049l")
    stdout.flush()

    return None


def display_banner(banner: str) -> None:
    """
    Display the banner in the terminal.
    Args:
        banner (str): The banner string to display.
    Returns:
        None
    Effect:
        Prints the banner to the terminal.
    """
    print(banner)

    return None


def read_prompt(prompt_marker: str) -> str:
    """
    Read user input from the terminal with a given prompt marker.
    Args:
        prompt_marker (str): The string to display as the prompt.
    Returns:
        str: The user input read from the terminal.
    Effect:
        Displays the prompt and waits for user input.
    """
    return input(prompt_marker)


def display_output(output_marker: str, output: str) -> None:
    """
    Display the output in the terminal with a given output marker.
    Args:
        output_marker (str): The string to display before the output.
        output (str): The output string to display.
    Returns:
        None
    Effect:
        Prints the output to the terminal with the specified marker.
    """
    print(output_marker + output)

    return None


def display_status(message: str) -> None:
    """
    Display a status message in the terminal.
    Args:
        message (str): The status message to display.
    Returns:
        None
    Effect:
        Prints the status message to the terminal.
    """
    print(message)

    return None


def display_error(message: str) -> None:
    """
    Display an error message in the terminal.
    Args:
        message (str): The error message to display.
    Returns:
        None
    Effect:
        Prints the error message to the terminal.
    """
    print(f"Error: {message}")

    return None


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

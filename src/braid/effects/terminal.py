### GLOBAL IMPORTS ###
from sys import stdout
import os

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


def get_terminal_size() -> tuple[int, int]:
    """
    Get the size of the terminal window in columns and lines.
    Args:
        None
    Returns:
        tuple[int, int]: A tuple containing the number of columns and lines in the terminal.
    Raises:
        ValueError: If the terminal size cannot be determined or is invalid.
        OSError: If the terminal size cannot be determined due to an OS error.
    """
    size = os.get_terminal_size(stdout.fileno())

    if size.columns <= 0 or size.lines <= 0:
        raise ValueError("Terminal size must be positive integers.")

    return size.columns, size.lines


def build_screen(
    width: int,
    height: int,
    banner: str,
    prompt_marker: str,
) -> list[str]:
    """
    build a virtual screen buffer with the given width, height, banner, and prompt
    marker.
    Args:
        width (int): The width of the screen buffer.
        height (int): The height of the screen buffer.
        banner (str): The banner string to display at the top of the screen.
        prompt_marker (str): The string to display as the prompt at the bottom of the screen.
    Returns:
        list[str]: A list of strings representing the virtual screen buffer.
    ASSUMPTIONS:
        1. we assume the dimensions are strictly positive integers.
    TODO:
        1. Handle cases where the banner is larger than the screen height.
        2. Handle cases where the `len()` is not accurate for ANSI escape sequences.
        3. Handle errors in indexing.
    """
    ### init the virtual buffer ###
    buffer = [" " * width for _ in range(height)]

    ### insert the banner ###
    banner_lines = banner.splitlines()
    for i, line in enumerate(banner_lines):
        if i >= height - 1:  # -1 for the prompt line
            break
        buffer[i] = line[:width].ljust(width)

    ### insert the prompt marker ###
    prompt_line = height - 1
    buffer[prompt_line] = prompt_marker[:width].ljust(width)

    return buffer


def draw_screen(buffer: list[str]) -> None:
    """
    Draw the virtual screen buffer to the terminal. For each line in the buffer, move
    the cursor to the beginning of the line, clear the line, and then print the line. On
    the last line, do not print the bottom right cell to avoid scrolling.
    Args:
        buffer (list[str]): A list of strings representing the virtual screen buffer.
    Returns:
        None
    Effect:
        Prints the virtual screen buffer to the terminal.
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    ### move cursor to top-left corner ###
    stdout.write(f"{ESCAPE}[H")

    ### draw the buffer ###
    for row_number, line in enumerate(buffer, start=1):
        ## Move cursor to the beginning of the ##
        stdout.write(f"{ESCAPE}[{row_number};1H")

        ## Clear the line  ##
        stdout.write(f"{ESCAPE}[2K")

        ## remove trailing spaces for better visibility ##
        visible_line = line.rstrip(" ")

        ## On the last line dont print the bottom right cell ##
        if row_number == len(buffer):
            bottom_right_cell_index = max(0, len(line) - 1)
            visible_line = visible_line[:bottom_right_cell_index]

        ## finally draw ##
        stdout.write(visible_line)

    stdout.flush()

    return None


def position_input_cursor(width: int, height: int, prompt_marker: str) -> None:
    """"""
    if not stdout.isatty():
        return None
    column = min(len(prompt_marker) + 1, width)

    stdout.write(f"{ESCAPE}[{height};{column}H")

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

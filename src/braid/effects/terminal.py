### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from sys import stdout
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core import State, Role, state
from .assets import TerminalAssets

### ~~~ TYPE DEFINITIONS ~~~ ###
TerminalSize = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Buffer:
    virtual_buffer: list[str]
    content_buffer: list[str]
    user_prompt_buffer: list[str]


### ~~~ STATE MANAGEMENT ~~~ ###
ESCAPE = "\x1b"


### ~~~ FUNCTIONS ~~~ ###
def use_alternate_screen() -> None:
    """
    switch to the alternate screen buffer
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049h")
    stdout.flush()

    return None


def restore_normal_screen() -> None:
    """
    switch back to the normal screen buffer
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049l")
    stdout.flush()

    return None


def get_terminal_size() -> TerminalSize:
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


def build_buffer(
    terminal_size: TerminalSize,
    terminal_assets: TerminalAssets,
    cur_state: State,
) -> Buffer:
    """
    build a virtual screen buffer that will hold all the conversation plus the banner
    plus the user prompt text area. this WONT be drawn ofc cuz its too long it will be
    rendered via an offset given from the bottom.
    Args:
        terminal_size (tuple[int, int]): A tuple containing the number of columns and
        lines in the terminal.
        terminal_assets (TerminalAssets): An object containing the banner and other
        state (State): The current state of the application.
    Returns:
        Buffer: An object containing the virtual screen buffer, user prompt, and cursor
        position.
    ASSUMPTIONS:
        1. we assume the dimensions are strictly positive integers.
        2. we assume the conversation messages are single-line for simplicity.
        3. we assume the terminal supports ANSI escape sequences.
    """
    ### unpack everything ###
    width, height = terminal_size
    banner, user_marker, assistant_marker = (
        terminal_assets.banner,
        terminal_assets.user_marker,
        terminal_assets.assistant_marker,
    )

    ### get the full conversation from the state ###
    conversation: list[State] = list(
        filter(
            lambda s: s.message.role in [Role.USER, Role.ASSISTANT],
            state.iter_states(cur_state),
        )
    )[::-1]  # reverse the order to have the latest message at the bottom

    ### calculate the virtual buffer height ###
    banner_height = len(banner.splitlines())
    conversation_height = len(
        conversation
    )  # assuming no multi-line messages for simplicity; TODO:
    user_marker_height = len(user_marker.splitlines())
    virtual_buffer_height: int = (
        banner_height + conversation_height + user_marker_height
    )

    ### init the buffer ###
    virtual_buffer: list[str] = [" " * width for _ in range(virtual_buffer_height)]

    ### insert the banner ###
    banner_lines = banner.splitlines()
    for i, line in enumerate(banner_lines):
        if i >= virtual_buffer_height:
            break
        virtual_buffer[i] = line[:width].ljust(width)

    ### insert the conversation ###
    for i, s in enumerate(conversation):
        ### get the message from the state ###
        msg = s.message
        ## get the marker ###
        marker = user_marker if msg.role == Role.USER else assistant_marker

        ## write to the buffer ##
        buffer_index = i + banner_height
        buffer_value = f"{marker} {msg.content}"[:width].ljust(width)
        virtual_buffer[buffer_index] = buffer_value

    content_buffer: list[str] = virtual_buffer[
        banner_height : banner_height + conversation_height
    ]

    ### insert the prompt marker ###
    user_marker_lines = user_marker.splitlines()
    user_marker_start = virtual_buffer_height - user_marker_height
    for i, line in enumerate(user_marker_lines):
        ## calc the index and value ##
        buffer_index = user_marker_start + i
        buffer_value = line[:width].ljust(width)

        ## save in the virtual buffer ##
        virtual_buffer[buffer_index] = buffer_value
    user_prompt_buffer: list[str] = virtual_buffer[user_marker_start:]

    ### scale the virtual buffer with padding if needed ###
    missing_rows: int = height - virtual_buffer_height
    if missing_rows > 0:
        virtual_buffer = [" " * width] * missing_rows + virtual_buffer
    """
    we are adding the missing rows to the top of the virtual buffer to ensure that the
    content is always aligned to the bottom of the terminal. this way, when we draw the
    buffer, the conversation will always appear above the user prompt, and the user
    prompt will always be at the bottom of the terminal, regardless of the terminal
    size. 
    """

    ### construct the buffer ###
    buffer: Buffer = Buffer(
        virtual_buffer=virtual_buffer,
        content_buffer=content_buffer,
        user_prompt_buffer=user_prompt_buffer,
    )

    return buffer


def draw_buffer(terminal_size: TerminalSize, buffer: Buffer) -> None:
    """
    Draw the virtual screen buffer to the terminal, ensuring that it fits within the
    visible area of the terminal. The function handles cursor positioning, line
    clearing, and avoids printing the bottom right cell on the last line to prevent
    scrolling.
    Args:
        terminal_size (tuple[int, int]): A tuple containing the number of columns and
        lines in the terminal.
        buffer (Buffer): The virtual screen buffer to be drawn, including the user
        prompt and cursor position.
    Returns:
        None
    Effect:
        Prints the virtual screen buffer to the terminal.
    """
    ### unpack the terminal size ###
    _, height = terminal_size
    virtual_buffer = buffer.virtual_buffer

    ### check if we are tty ###
    if not stdout.isatty():
        return None

    ### move cursor to top-left corner ###
    stdout.write(f"{ESCAPE}[H")

    ### make the cut ###
    visible: list[str] = virtual_buffer[-height:]

    ### draw the buffer ###
    for row_number, line in enumerate(visible[-terminal_size[1] :], start=1):
        """
        Draw a single line of the virtual screen buffer to the terminal. Move the cursor
        to the beginning of the line, clear the line, and then print the line. On the
        last line, do not print the bottom right cell to avoid scrolling.
        """
        ## Move cursor to the beginning of the ##
        stdout.write(f"{ESCAPE}[{row_number};1H")

        ## Clear the line  ##
        stdout.write(f"{ESCAPE}[2K")

        ## remove trailing spaces for better visibility ##
        visible_line = line.rstrip(" ")

        ## On the last line dont print the bottom right cell ##
        if row_number == height:
            bottom_right_cell_index = max(0, len(line) - 1)
            visible_line = visible_line[:bottom_right_cell_index]

        ## finally draw ##
        stdout.write(visible_line)

    stdout.flush()

    return None


def position_input_cursor(terminal_size: TerminalSize, prompt_marker: str) -> None:
    """
    Position the cursor at the beginning of the input line in the terminal.
    Args:
        terminal_size (tuple[int, int]): A tuple containing the number of columns and lines in the terminal.
        prompt_marker (str): The string to display as the prompt at the bottom of the screen.
    Returns:
        None
    Effect:
        Moves the cursor to the beginning of the input line in the terminal.
    """
    width, height = terminal_size
    if not stdout.isatty():
        return None
    column = min(len(prompt_marker) + 1, width)

    stdout.write(f"{ESCAPE}[{height};{column}H")

    stdout.flush()

    return None


if __name__ == "__main__":
    terminal_size = get_terminal_size()
    s = state.append_message(
        state.append_message(
            state.append_message(
                state.append_message(
                    state.init_state(state.Configuration(), ""),
                    "hello",
                    Role.USER,
                ),
                "hi there",
                Role.ASSISTANT,
            ),
            "what do you think of the weather",
            Role.USER,
        ),
        "its pretty nice outside ngl",
        Role.ASSISTANT,
    )
    buffer = build_buffer(
        terminal_size, TerminalAssets("BRAID", "you >", "assistant >"), s
    )
    use_alternate_screen()
    while True:
        draw_buffer(terminal_size, buffer)
        position_input_cursor(terminal_size, "you >")
        user_input = input()
        if user_input.lower() in ["exit", "quit"]:
            break
    restore_normal_screen()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

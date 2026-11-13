### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from sys import stdout
import textwrap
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


def wrap_text(text: str, width: int) -> list[str]:
    """
    Wrap text into terminal rows while preserving explicit line breaks and spaces.
    Width is measured in characters; terminal display widths are not handled yet.
    """
    if width <= 0:
        raise ValueError("Wrapping width must be positive.")

    wrapper = textwrap.TextWrapper(
        width=width,
        expand_tabs=False,
        replace_whitespace=False,
        drop_whitespace=False,
        break_long_words=True,
        break_on_hyphens=False,
    )
    rows: list[str] = []
    for line in text.split("\n"):
        rows.extend(wrapper.wrap(line) or [""])

    return rows


def build_prompt_buffer(prompt_marker: str, width: int) -> list[str]:
    """
    Wrap the prompt and leave a cell available for the input cursor.
    Args:
        prompt_marker (str): The string to display as the prompt at the bottom of the screen.
        width (int): The width of the terminal in characters.
    Returns:
        list[str]: A list of strings representing the wrapped prompt lines, with an
        additional empty line if the last line is full.
    """
    rows = wrap_text(prompt_marker, width)
    if len(rows[-1]) >= width:
        rows.append("")
    return rows


def build_buffer(
    terminal_size: TerminalSize,
    terminal_assets: TerminalAssets,
    cur_state: State,
    *,
    status: str = "",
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
        2. widths are measured in characters, without ANSI or wide-character handling.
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

    ### wrap the banner and conversation into terminal rows ###
    content_buffer: list[str] = wrap_text(banner, width) if banner else []
    for s in conversation:
        msg = s.message
        marker = user_marker if msg.role == Role.USER else assistant_marker
        separator = "" if not marker or marker[-1].isspace() else " "
        content_buffer.extend(wrap_text(f"{marker}{separator}{msg.content}", width))
    if status:
        content_buffer.extend(wrap_text(status, width))

    ### wrap the fixed prompt separately from the scrollable content ###
    user_prompt_buffer = build_prompt_buffer(user_marker, width)
    if len(user_prompt_buffer) >= height:
        raise ValueError("Terminal is too short for the prompt and conversation.")

    virtual_buffer = content_buffer + user_prompt_buffer

    ### scale the virtual buffer with padding if needed ###
    missing_rows: int = height - len(virtual_buffer)
    if missing_rows > 0:
        virtual_buffer = [" " * width] * missing_rows + virtual_buffer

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
            bottom_right_cell_index = max(0, terminal_size[0] - 1)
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
    prompt_rows = build_prompt_buffer(prompt_marker, width)
    column = len(prompt_rows[-1]) + 1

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
    try:
        while True:
            draw_buffer(terminal_size, buffer)
            position_input_cursor(terminal_size, "you >")
            user_input = input()
            if user_input.lower() in ["exit", "quit"]:
                break
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        restore_normal_screen()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

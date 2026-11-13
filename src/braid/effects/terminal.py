### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from sys import stdin, stdout
import unicodedata
import termios
import select
import codecs
import tty
import re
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
ANSI_SEQUENCE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)")
SGR_SEQUENCE = re.compile(r"\x1b\[[0-9;:]*m\Z")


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
    Wrap text into terminal rows, preserving line breaks and ANSI SGR styling.
    Args:
        text (str): The text to wrap.
        width (int): The available width in terminal cells.
    Returns:
        list[str]: The wrapped rows, with styling reset at each row boundary.
    """
    if width <= 0:
        raise ValueError("Wrapping width must be positive.")

    rows: list[str] = []
    current = ""
    columns = 0
    styles: list[str] = []
    index = 0
    while index < len(text):
        match = ANSI_SEQUENCE.match(text, index)
        if match:
            sequence = match.group()
            index = match.end()
            if SGR_SEQUENCE.fullmatch(sequence):
                params = sequence[2:-1].split(";")
                if params[0] in ("", "0"):
                    styles = []
                styles.append(sequence)
                current += sequence
            continue

        char = text[index]
        index += 1
        if char == "\n":
            rows.append(current + (f"{ESCAPE}[0m" if styles else ""))
            current = "".join(styles)
            columns = 0
            continue
        if char == "\t":
            char = " "
        if ord(char) < 32 or 0x7F <= ord(char) < 0xA0:
            continue
        char_width = character_width(char)
        if char_width > width:
            char, char_width = "�", 1
        if columns + char_width > width:
            rows.append(current + (f"{ESCAPE}[0m" if styles else ""))
            current = "".join(styles)
            columns = 0
        current += char
        columns += char_width

    rows.append(current + (f"{ESCAPE}[0m" if styles else ""))

    return rows


def character_width(char: str) -> int:
    """
    Measure a character in terminal cells.
    Args:
        char (str): One Unicode character.
    Returns:
        int: Zero for combining characters, two for wide characters, otherwise one.
    """
    if unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def display_width(text: str) -> int:
    """
    Measure visible terminal cells without counting ANSI control sequences.
    Args:
        text (str): A single terminal row.
    Returns:
        int: The number of visible cells.
    """
    plain = ANSI_SEQUENCE.sub("", text)
    return sum(character_width(char) for char in plain)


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
    if width < 2:
        raise ValueError("Terminal is too narrow for input.")
    rows = wrap_text(prompt_marker, width)
    if display_width(rows[-1]) >= width - 1:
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
        visible_line = line

        ## On the last line dont print the bottom right cell ##
        if row_number == height:
            visible_line = wrap_text(visible_line, max(1, terminal_size[0] - 1))[0]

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
    column = display_width(prompt_rows[-1]) + 1

    stdout.write(f"{ESCAPE}[{height};{column}H")

    stdout.flush()

    return None


def draw_input(terminal_size: TerminalSize, prompt_marker: str, text: str, cursor: int) -> None:
    """
    Draw the prompt and a horizontally scrolling input line.
    Args:
        terminal_size (TerminalSize): The terminal width and height.
        prompt_marker (str): The prompt marker to display.
        text (str): The editable user input.
        cursor (int): The character index of the input cursor.
    Returns:
        None
    Effect:
        Updates the terminal's input row and cursor position.
    """
    width, height = terminal_size
    prompt = build_prompt_buffer(prompt_marker, width)[-1]
    prompt_width = display_width(prompt)
    capacity = width - prompt_width - 1
    start = 0
    while start < cursor and sum(character_width(c) for c in text[start:cursor]) > capacity:
        start += 1
    visible = ""
    used = 0
    for char in text[start:]:
        cells = character_width(char)
        if used + cells > capacity:
            break
        visible += char
        used += cells
    column = prompt_width + sum(character_width(c) for c in text[start:cursor]) + 1
    stdout.write(f"{ESCAPE}[{height};1H{ESCAPE}[2K{prompt}{visible}{ESCAPE}[{height};{column}H")
    stdout.flush()


def read_input(redraw: Callable[[str, int], None]) -> str:
    """
    Read an editable input line without scrolling the terminal.
    Args:
        redraw (Callable): Draws the current input and cursor position.
    Returns:
        str: The submitted input line.
    Effect:
        Reads keys and temporarily switches the terminal to cbreak mode.
    """
    if not stdin.isatty():
        raise OSError("Braid requires an interactive input terminal.")
    fd = stdin.fileno()
    original = termios.tcgetattr(fd)
    text = ""
    cursor = 0
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        tty.setcbreak(fd)
        redraw(text, cursor)
        while True:
            ready, _, _ = select.select([fd], [], [], 0.1)
            if not ready:
                redraw(text, cursor)
                continue
            data = os.read(fd, 1)
            if not data:
                raise EOFError
            if data == b"\x03":
                raise KeyboardInterrupt
            if data == b"\x04":
                if not text:
                    raise EOFError
                text = text[:cursor] + text[cursor + 1 :]
            elif data in (b"\r", b"\n"):
                return text
            elif data in (b"\x7f", b"\x08"):
                if cursor:
                    text = text[: cursor - 1] + text[cursor:]
                    cursor -= 1
            elif data == b"\x01":
                cursor = 0
            elif data == b"\x05":
                cursor = len(text)
            elif data == b"\x1b":
                sequence = b""
                while len(sequence) < 16 and select.select([fd], [], [], 0.03)[0]:
                    sequence += os.read(fd, 1)
                    if sequence.startswith(b"[") and sequence[-1:] in b"ABCDEFGHF~":
                        break
                if sequence == b"[D":
                    cursor = max(0, cursor - 1)
                elif sequence == b"[C":
                    cursor = min(len(text), cursor + 1)
                elif sequence in (b"[H", b"[1~", b"[7~", b"OH"):
                    cursor = 0
                elif sequence in (b"[F", b"[4~", b"[8~", b"OF"):
                    cursor = len(text)
                elif sequence == b"[3~":
                    text = text[:cursor] + text[cursor + 1 :]
            else:
                char = decoder.decode(data)
                if char and all(c.isprintable() for c in char):
                    text = text[:cursor] + char + text[cursor:]
                    cursor += len(char)
            redraw(text, cursor)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, original)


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

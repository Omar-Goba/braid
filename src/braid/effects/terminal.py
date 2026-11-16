### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from sys import stdin, stdout
from functools import wraps
import unicodedata
import termios
import select
import codecs
import tty
import re
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core.errors import TerminalError, TerminalErrorKind, create_terminal_error
from ..core import State, Role, state, result, Ok, Result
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
ANSI_SEQUENCE = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)"
)
SGR_SEQUENCE = re.compile(r"\x1b\[[0-9;:]*m\Z")


### ~~~ FUNCTIONS ~~~ ###
def terminal_io[**P, T](
    operation: Callable[P, T],
) -> Callable[P, Result[T, TerminalError]]:
    """
    Convert terminal I/O failures into terminal error results.
    Args:
        operation (Callable): The terminal operation to call.
    Returns:
        Callable: An operation returning Ok or Err.
    """

    @wraps(operation)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> Result[T, TerminalError]:
        try:
            return Ok(operation(*args, **kwargs))
        except (OSError, ValueError, termios.error) as e:
            return create_terminal_error(
                TerminalErrorKind.IO_FAILURE, f"Terminal I/O failed: {e}"
            )

    return wrapped


@terminal_io
def use_alternate_screen() -> None:
    """
    Switch to the alternate screen buffer.
    Args:
        None
    Returns:
        Result[None, TerminalError]: Ok on success, otherwise a terminal error.
    Effect:
        Writes the alternate-screen sequence to the terminal.
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049h")
    stdout.flush()

    return None


@terminal_io
def restore_normal_screen() -> None:
    """
    Switch back to the normal screen buffer.
    Args:
        None
    Returns:
        Result[None, TerminalError]: Ok on success, otherwise a terminal error.
    Effect:
        Writes the normal-screen sequence to the terminal.
    """
    ### check if we are tty ###
    if not stdout.isatty():
        return None

    stdout.write(f"{ESCAPE}[?1049l")
    stdout.flush()

    return None


def get_terminal_size() -> Result[TerminalSize, TerminalError]:
    """
    Get the size of the terminal window in columns and lines.
    Args:
        None
    Returns:
        Result[TerminalSize, TerminalError]: The terminal size or an error.
    """
    try:
        size = os.get_terminal_size(stdout.fileno())
    except (OSError, ValueError) as e:
        return create_terminal_error(
            TerminalErrorKind.IO_FAILURE, f"Cannot read terminal size: {e}"
        )

    if size.columns <= 0 or size.lines <= 0:
        return create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Terminal size must be positive integers."
        )

    return Ok((size.columns, size.lines))


def _wrap_text(text: str, width: int) -> list[str]:
    """
    Wrap text into terminal rows, preserving line breaks and ANSI SGR styling.
    Args:
        text (str): The text to wrap.
        width (int): The available width in terminal cells.
    Returns:
        list[str]: The wrapped rows, with styling reset at each row boundary.
    """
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


def wrap_text(text: str, width: int) -> Result[list[str], TerminalError]:
    """
    Wrap text into terminal rows.
    Args:
        text (str): Text to wrap.
        width (int): Available terminal cells.
    Returns:
        Result[list[str], TerminalError]: Wrapped rows or a size error.
    """
    if width <= 0:
        return create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Wrapping width must be positive."
        )
    return Ok(_wrap_text(text, width))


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


def _build_prompt_buffer(prompt_marker: str, width: int) -> list[str]:
    """
    Wrap the prompt and leave a cell available for the input cursor.
    Args:
        prompt_marker (str): The string to display as the prompt at the bottom of the screen.
        width (int): The width of the terminal in cells.
    Returns:
        list[str]: A list of strings representing the wrapped prompt lines, with an
        additional empty line if the last line is full.
    """
    rows = _wrap_text(prompt_marker, width)
    if display_width(rows[-1]) >= width - 1:
        rows.append("")
    return rows


def build_prompt_buffer(
    prompt_marker: str, width: int
) -> Result[list[str], TerminalError]:
    """
    Wrap a prompt and reserve room for the input cursor.
    Args:
        prompt_marker (str): The prompt to display.
        width (int): Available terminal cells.
    Returns:
        Result[list[str], TerminalError]: Prompt rows or a size error.
    """
    if width < 2:
        return create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Terminal is too narrow for input."
        )
    return Ok(_build_prompt_buffer(prompt_marker, width))


def build_buffer(
    terminal_size: TerminalSize,
    terminal_assets: TerminalAssets,
    cur_state: State,
    *,
    status: str = "",
) -> Result[Buffer, TerminalError]:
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
        Result[Buffer, TerminalError]: A buffer containing the transcript and prompt,
        or an error if the terminal is too small.
    ASSUMPTIONS:
        1. ANSI SGR styling is preserved; other terminal control sequences are removed.
    """
    ### unpack everything ###
    width, height = terminal_size
    if width < 2 or height <= 0:
        return create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Terminal dimensions are too small."
        )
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
    content_buffer: list[str] = _wrap_text(banner, width) if banner else []
    for s in conversation:
        msg = s.message
        marker = user_marker if msg.role == Role.USER else assistant_marker
        separator = "" if not marker or marker[-1].isspace() else " "
        content_buffer.extend(_wrap_text(f"{marker}{separator}{msg.content}", width))
    if status:
        content_buffer.extend(_wrap_text(status, width))

    ### wrap the fixed prompt separately from the scrollable content ###
    user_prompt_buffer = _build_prompt_buffer(user_marker, width)
    if len(user_prompt_buffer) >= height:
        return create_terminal_error(
            TerminalErrorKind.INVALID_SIZE,
            "Terminal is too short for the prompt and conversation.",
        )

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

    return Ok(buffer)


@terminal_io
def draw_buffer(
    terminal_size: TerminalSize, buffer: Buffer, scroll_offset: int = 0
) -> None:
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
        scroll_offset (int): Number of transcript rows to scroll up from the latest.
    Returns:
        Result[None, TerminalError]: Ok on success, otherwise a terminal error.
    Effect:
        Prints the virtual screen buffer to the terminal.
    """
    ### unpack the terminal size ###
    _, height = terminal_size

    ### check if we are tty ###
    if not stdout.isatty():
        return None

    ### move cursor to top-left corner ###
    stdout.write(f"{ESCAPE}[H")

    ### select transcript rows while keeping the prompt fixed ###
    available = max(0, height - len(buffer.user_prompt_buffer))
    max_offset = max(0, len(buffer.content_buffer) - available)
    offset = min(max(0, scroll_offset), max_offset)
    end = len(buffer.content_buffer) - offset
    content = buffer.content_buffer[max(0, end - available) : end]
    visible = [""] * (available - len(content)) + content + buffer.user_prompt_buffer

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
            visible_line = _wrap_text(visible_line, max(1, terminal_size[0] - 1))[0]

        ## finally draw ##
        stdout.write(visible_line)

    stdout.flush()

    return None


@terminal_io
def position_input_cursor(terminal_size: TerminalSize, prompt_marker: str) -> None:
    """
    Position the cursor at the beginning of the input line in the terminal.
    Args:
        terminal_size (tuple[int, int]): A tuple containing the number of columns and lines in the terminal.
        prompt_marker (str): The string to display as the prompt at the bottom of the screen.
    Returns:
        Result[None, TerminalError]: Ok on success, otherwise a terminal error.
    Effect:
        Moves the cursor to the beginning of the input line in the terminal.
    """
    width, height = terminal_size
    if not stdout.isatty():
        return None
    prompt_rows = _build_prompt_buffer(prompt_marker, width)
    column = display_width(prompt_rows[-1]) + 1

    stdout.write(f"{ESCAPE}[{height};{column}H")

    stdout.flush()

    return None


@terminal_io
def draw_input(
    terminal_size: TerminalSize, prompt_marker: str, text: str, cursor: int
) -> None:
    """
    Draw the prompt and a horizontally scrolling input line.
    Args:
        terminal_size (TerminalSize): The terminal width and height.
        prompt_marker (str): The prompt marker to display.
        text (str): The editable user input.
        cursor (int): The character index of the input cursor.
    Returns:
        Result[None, TerminalError]: Ok on success, otherwise a terminal error.
    Effect:
        Updates the terminal's input row and cursor position.
    """
    width, height = terminal_size
    prompt = _build_prompt_buffer(prompt_marker, width)[-1]
    prompt_width = display_width(prompt)
    capacity = width - prompt_width - 1
    start = 0
    while (
        start < cursor
        and sum(character_width(c) for c in text[start:cursor]) > capacity
    ):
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
    stdout.write(
        f"{ESCAPE}[{height};1H{ESCAPE}[2K{prompt}{visible}{ESCAPE}[{height};{column}H"
    )
    stdout.flush()


def render_frame(
    text: str,
    cursor: int,
    scroll_offset: int,
    *,
    terminal_assets: TerminalAssets,
    cur_state: State,
    status: str = "",
) -> Result[int, TerminalError]:
    """
    Render the conversation and input and calculate the available scroll range.
    Args:
        text (str): The current input text.
        cursor (int): The input cursor position.
        scroll_offset (int): The number of conversation rows to scroll up.
        terminal_assets (TerminalAssets): The assets used in the terminal.
        cur_state (State): The current state of the conversation.
        status (str): An optional status to display after the conversation.
    Returns:
        Result[int, TerminalError]: The maximum scroll offset or a terminal error.
    Effect:
        Reads the terminal size and writes the frame to the terminal.
    """
    ### 1. get the terminal size ###
    terminal_size_result = get_terminal_size()
    if not result.is_ok(terminal_size_result):
        return terminal_size_result
    terminal_size = terminal_size_result.value

    ### 2. build the virtual buffer ###
    buffer_result = build_buffer(
        terminal_size, terminal_assets, cur_state, status=status
    )
    if not result.is_ok(buffer_result):
        return buffer_result
    buffer = buffer_result.value

    ### 3. draw the buffer and input ###
    draw_result = draw_buffer(terminal_size, buffer, scroll_offset)
    if not result.is_ok(draw_result):
        return draw_result
    input_result = draw_input(terminal_size, terminal_assets.user_marker, text, cursor)
    if not result.is_ok(input_result):
        return input_result

    ### 4. calculate the maximum scroll offset ###
    available = terminal_size[1] - len(buffer.user_prompt_buffer)
    return Ok(max(0, len(buffer.content_buffer) - available))


def _read_input(
    redraw: Callable[[str, int, int], Result[int, TerminalError]],
) -> Result[str | None, TerminalError]:
    """
    Read an editable input line without scrolling the terminal.
    Args:
        redraw (Callable): Draws the input and scroll offset; returns the maximum offset.
    Returns:
        Result[str | None, TerminalError]: Submitted input, None on exit, or an error.
    Effect:
        Reads keys in cbreak mode; Ctrl-J and Ctrl-K scroll the transcript.
    """
    fd = stdin.fileno()
    original = termios.tcgetattr(fd)
    text = ""
    cursor = 0
    scroll_offset = 0
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        tty.setcbreak(fd)
        ### preserve Enter as carriage return so Ctrl-J remains distinguishable ###
        input_mode = termios.tcgetattr(fd)
        input_mode[0] &= ~termios.ICRNL
        termios.tcsetattr(fd, termios.TCSANOW, input_mode)
        drawn = redraw(text, cursor, scroll_offset)
        if not result.is_ok(drawn):
            return drawn
        scroll_offset = min(scroll_offset, drawn.value)
        size_result = get_terminal_size()
        if not result.is_ok(size_result):
            return size_result
        last_size = size_result.value
        while True:
            ready, _, _ = select.select([fd], [], [], 0.1)
            if not ready:
                size_result = get_terminal_size()
                if not result.is_ok(size_result):
                    return size_result
                if size_result.value != last_size:
                    last_size = size_result.value
                    drawn = redraw(text, cursor, scroll_offset)
                    if not result.is_ok(drawn):
                        return drawn
                    scroll_offset = min(scroll_offset, drawn.value)
                continue
            data = os.read(fd, 1)
            if not data:
                return Ok(None)
            if data == b"\x03":
                return Ok(None)
            if data == b"\x04":
                if not text:
                    return Ok(None)
                text = text[:cursor] + text[cursor + 1 :]
            elif data == b"\r":
                return Ok(text)
            elif data == b"\n":
                scroll_offset = max(0, scroll_offset - 1)
            elif data == b"\x0b":
                scroll_offset += 1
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
                elif sequence == b"[A":
                    scroll_offset += 1
                elif sequence == b"[B":
                    scroll_offset = max(0, scroll_offset - 1)
                elif sequence == b"[5~":
                    scroll_offset += 5
                elif sequence == b"[6~":
                    scroll_offset = max(0, scroll_offset - 5)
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
            drawn = redraw(text, cursor, scroll_offset)
            if not result.is_ok(drawn):
                return drawn
            scroll_offset = min(scroll_offset, drawn.value)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, original)


def read_input(
    redraw: Callable[[str, int, int], Result[int, TerminalError]],
) -> Result[str | None, TerminalError]:
    """
    Read an editable line and report expected terminal failures as Results.
    Args:
        redraw (Callable): Draws the input and returns the maximum scroll offset.
    Returns:
        Result[str | None, TerminalError]: Input, None on exit, or a terminal error.
    Effect:
        Reads keys and temporarily changes terminal mode.
    """
    try:
        if not stdin.isatty():
            return create_terminal_error(
                TerminalErrorKind.IO_FAILURE,
                "Braid requires an interactive input terminal.",
            )
        return _read_input(redraw)
    except KeyboardInterrupt, EOFError:
        return Ok(None)
    except (OSError, ValueError, termios.error) as e:
        return create_terminal_error(
            TerminalErrorKind.IO_FAILURE, f"Terminal input failed: {e}"
        )


if __name__ == "__main__":
    from .assets import load_assets, parse_assets_paths

    size_result = get_terminal_size()
    if not result.is_ok(size_result):
        raise SystemExit(size_result.error.message)
    terminal_size = size_result.value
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
    paths_result = parse_assets_paths({})
    if not result.is_ok(paths_result):
        raise SystemExit(paths_result.error.message)
    assets_result = load_assets(paths_result.value)
    if not result.is_ok(assets_result):
        raise SystemExit(assets_result.error.message)
    terminal_assets = assets_result.value.terminal_assets
    buffer_result = build_buffer(terminal_size, terminal_assets, s)
    if not result.is_ok(buffer_result):
        raise SystemExit(buffer_result.error.message)
    buffer = buffer_result.value
    entered = use_alternate_screen()
    if not result.is_ok(entered):
        raise SystemExit(entered.error.message)
    try:
        while True:
            drawn = draw_buffer(terminal_size, buffer)
            if not result.is_ok(drawn):
                raise SystemExit(drawn.error.message)

            def redraw(
                text: str, cursor: int, scroll_offset: int
            ) -> Result[int, TerminalError]:
                """
                Draw the preview input and report the available scroll range.
                Args:
                    text (str): The input text.
                    cursor (int): The cursor position in the input.
                    scroll_offset (int): The current transcript offset.
                Returns:
                    Result[int, TerminalError]: Maximum offset or an error.
                """
                drawn = draw_buffer(terminal_size, buffer, scroll_offset)
                if not result.is_ok(drawn):
                    return drawn
                input_drawn = draw_input(
                    terminal_size, terminal_assets.user_marker, text, cursor
                )
                if not result.is_ok(input_drawn):
                    return input_drawn
                available = terminal_size[1] - len(buffer.user_prompt_buffer)
                return Ok(max(0, len(buffer.content_buffer) - available))

            input_result = read_input(redraw)
            if not result.is_ok(input_result):
                raise SystemExit(input_result.error.message)
            user_input = input_result.value
            if user_input is None or user_input.lower() in ["exit", "quit"]:
                break
    finally:
        restored = restore_normal_screen()
        if not result.is_ok(restored):
            print(f"Terminal restore failed: {restored.error.message}")
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

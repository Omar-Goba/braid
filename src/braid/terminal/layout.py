### ~~~ GLOBAL IMPORTS ~~~ ###
from json import dumps
from typing import Any
import unicodedata
import re

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import State, Role, Message, state
from .model import TerminalAssets, TerminalSize, Buffer
from .errors import TerminalError, TerminalErrorKind
from braid.tools import ToolCall
from braid.fp import Result, Ok
from . import errors


### ~~~ STATE MANAGEMENT ~~~ ###
ANSI_SEQUENCE = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|.)"
)
SGR_SEQUENCE = re.compile(r"\x1b\[[0-9;:]*m\Z")


### ~~~ FUNCTIONS ~~~ ###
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
            rows.append(current + ("\x1b[0m" if styles else ""))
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
            rows.append(current + ("\x1b[0m" if styles else ""))
            current = "".join(styles)
            columns = 0
        current += char
        columns += char_width

    rows.append(current + ("\x1b[0m" if styles else ""))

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
        return errors.create_terminal_error(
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
        return errors.create_terminal_error(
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
    """Build the full transcript and prompt before applying a scroll offset.

    Args:
        terminal_size: Available columns and rows.
        terminal_assets: Banner and prompt markers used to lay out the transcript.
        cur_state: Conversation whose messages appear in the transcript.
        status: Optional text displayed after the conversation.

    Returns:
        The virtual buffer or a terminal error if the dimensions are too small.
    """
    ### unpack everything ###
    width, height = terminal_size
    if width < 2 or height <= 0:
        return errors.create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Terminal dimensions are too small."
        )
    banner, user_marker, assistant_marker = (
        terminal_assets.banner,
        terminal_assets.user_marker,
        terminal_assets.assistant_marker,
    )

    ### get the full conversation from the state ###
    conversation: list[Message] = state.get_conversation(cur_state)

    ### wrap the banner and conversation into terminal rows ###
    content_buffer: list[str] = _wrap_text(banner, width) if banner else []
    for msg in conversation:
        marker = user_marker if msg.role == Role.USER else assistant_marker
        separator = "" if not marker or marker[-1].isspace() else " "
        content_buffer.extend(_wrap_text(f"{marker}{separator}{msg.content}", width))
    if status:
        content_buffer.extend(_wrap_text(status, width))

    ### wrap the fixed prompt separately from the scrollable content ###
    user_prompt_buffer = _build_prompt_buffer(user_marker, width)
    if len(user_prompt_buffer) >= height:
        return errors.create_terminal_error(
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


def max_scroll_offset(buffer: Buffer, height: int) -> int:
    """Return how far the conversation can scroll while the prompt stays fixed.

    Args:
        buffer: Wrapped conversation and prompt rows.
        height: Number of rows on screen.

    Returns:
        Maximum offset in transcript rows.
    """
    available = max(0, height - len(buffer.user_prompt_buffer))
    return max(0, len(buffer.content_buffer) - available)


def visible_rows(
    terminal_size: TerminalSize, buffer: Buffer, scroll_offset: int
) -> list[str]:
    """Select the transcript window and reserve the bottom-right cell.

    Args:
        terminal_size: Width and height in terminal cells.
        buffer: Wrapped conversation and prompt rows.
        scroll_offset: Requested distance from the latest row.

    Returns:
        Rows to draw from top to bottom, including the fixed prompt.
    """
    width, height = terminal_size
    available = max(0, height - len(buffer.user_prompt_buffer))
    offset = min(max(0, scroll_offset), max_scroll_offset(buffer, height))
    end = len(buffer.content_buffer) - offset
    content = buffer.content_buffer[max(0, end - available) : end]
    visible = [""] * (available - len(content)) + content + buffer.user_prompt_buffer
    rows = visible[-height:]
    if rows:
        rows[-1] = _wrap_text(rows[-1], max(1, width - 1))[0]
    return rows


def input_line(
    width: int, prompt_marker: str, text: str, cursor: int
) -> tuple[str, int]:
    """Fit the draft beside the last prompt row while keeping the cursor visible.

    Args:
        width: Available terminal columns.
        prompt_marker: User prompt, including any styles.
        text: Current draft.
        cursor: Character index within the draft.

    Returns:
        The visible input row and the one-based cursor column.
    """
    prompt = _build_prompt_buffer(prompt_marker, width)[-1]
    prompt_width = display_width(prompt)
    capacity = width - prompt_width - 1
    start = 0
    cursor_width = sum(character_width(c) for c in text[:cursor])
    while start < cursor and cursor_width > capacity:
        cursor_width -= character_width(text[start])
        start += 1
    visible = ""
    used = 0
    for char in text[start:]:
        cells = character_width(char)
        if used + cells > capacity:
            break
        visible += char
        used += cells
    column = prompt_width + cursor_width + 1
    return prompt + visible, column


def format_approval_prompt(tool_call: ToolCall) -> str:
    """Format a tool call for review before execution.

    Args:
        tool_call: Requested tool and its JSON arguments.

    Returns:
        A styled prompt with escaped arguments and denial as the default.
    """
    ### escape tool-supplied text before adding terminal colours ###
    name = dumps(tool_call.name)[1:-1]
    args = [(dumps(key)[1:-1], value) for key, value in tool_call.args.items()]
    key_width = max((len(key) for key, _ in args), default=0)
    reset = "\x1b[0m"

    def format_arg(i: int, key: str, value: Any) -> str:
        """Align one argument and mark the last branch of the tree."""
        branch = "└─" if i == len(args) - 1 else "├─"
        return (
            f"  \x1b[2m{branch}{reset} \x1b[36m{key:<{key_width}}{reset}"
            f" : {dumps(value)}"
        )

    ### compose the approval prompt ###
    header = f"\x1b[1;35m/\\/\\/\\  permission required{reset}"
    tool = f"  \x1b[1;33m{name}{reset}"
    arg_lines = [format_arg(i, key, value) for i, (key, value) in enumerate(args)]
    footer = f"\x1b[32m[y]{reset} allow    \x1b[1;31m[N]{reset} deny"
    return "\n".join([header, "", tool, *arg_lines, "", footer])


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

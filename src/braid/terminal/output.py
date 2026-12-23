### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from functools import partial
from itertools import cycle
from sys import stdout

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import TerminalAssets, TerminalSize, Buffer
from braid.fp import result, Result, Ok
from braid.conversation import State
from .errors import TerminalError
from . import layout, screen


### ~~~ FUNCTIONS ~~~ ###
@screen.terminal_io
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
    if not stdout.isatty():
        return

    stdout.write(f"{screen.ESCAPE}[H")
    rows = layout.visible_rows(terminal_size, buffer, scroll_offset)
    for row_number, line in enumerate(rows, start=1):
        stdout.write(f"{screen.ESCAPE}[{row_number};1H{screen.ESCAPE}[2K{line}")
    stdout.flush()


@screen.terminal_io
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
    line, column = layout.input_line(width, prompt_marker, text, cursor)
    stdout.write(
        f"{screen.ESCAPE}[{height};1H{screen.ESCAPE}[2K{line}"
        f"{screen.ESCAPE}[{height};{column}H"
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
    terminal_size_result = screen.get_terminal_size()
    if not result.is_ok(terminal_size_result):
        return terminal_size_result
    terminal_size = terminal_size_result.value

    ### 2. build the virtual buffer ###
    buffer_result = layout.build_buffer(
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
    return Ok(layout.max_scroll_offset(buffer, terminal_size[1]))


def make_animator(
    terminal_assets: TerminalAssets,
    cur_state: State,
    request_cancellation: Callable[[], None],
) -> Callable[[], Result[int, TerminalError]]:
    """
    Create an animator function that cycles through throbber frames and renders the
    current state of the conversation.
    Args:
        terminal_assets (TerminalAssets): The assets used in the terminal.
        cur_state (State): The current state of the conversation.
    Returns:
        Callable[[], Result[int, TerminalError]]: A function that when called, renders
        the next frame of the throbber and returns the maximum scroll offset or a
        terminal error.
    Effect:
        Creates a closure that maintains the state of the throbber animation and
        renders the conversation frame on each call.
    """
    spinner = cycle(terminal_assets.throbber.frames)
    render_pending = partial(
        render_frame,
        "",
        0,
        0,
        terminal_assets=terminal_assets,
        cur_state=cur_state,
    )

    def animate() -> Result[int, TerminalError]:
        """
        Render the next frame of the throbber animation and return the maximum scroll
        offset or a terminal error.
        Args:
            None
        Returns:
            Result[int, TerminalError]: The maximum scroll offset or a terminal error.
        """
        try:
            frame = next(spinner)
            return render_pending(status=frame)
        except KeyboardInterrupt:
            request_cancellation()
            return Ok(0)

    return animate

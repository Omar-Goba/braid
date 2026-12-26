### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from signal import signal, SIGINT
from types import FrameType
from sys import stdin
import termios
import select
import codecs
import tty
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import TerminalError, TerminalErrorKind
from braid.fp import result, Result, Ok
from .model import InterruptConsumer
from . import errors, screen


### ~~~ FUNCTIONS ~~~ ###
def _configure_terminal(fd: int) -> None:
    """
    Configure the terminal to read individual keystrokes.
    Args:
        fd (int): The file descriptor for the input terminal.
    Effect:
        Enters cbreak mode and preserves carriage returns so the input loop
        can distinguish Enter from Ctrl-J.
    """
    tty.setcbreak(fd)
    input_mode = termios.tcgetattr(fd)
    input_mode[0] &= ~termios.ICRNL  # to distinguish between enter and ctr J
    termios.tcsetattr(fd, termios.TCSANOW, input_mode)


def _read_escape_sequence(fd: int) -> bytes:
    """
    Read the rest of an escape sequence after receiving the Esc prefix.
    Args:
        fd (int): The file descriptor for the input terminal.
    Returns:
        bytes: The Esc prefix followed by the bytes read so far.
    Effect:
        Reads up to 16 additional bytes, waiting up to 30 ms for each byte.
    """
    sequence = b""
    while len(sequence) < 16 and select.select([fd], [], [], 0.03)[0]:
        byte = os.read(fd, 1)
        if not byte:
            break
        sequence += byte
        if sequence.startswith(b"[") and byte in b"ABCDEFGH~":
            break
    return b"\x1b" + sequence


def _read_input(
    redraw: Callable[[str, int, int], Result[int, TerminalError]],
    consume_interrupt: InterruptConsumer,
) -> Result[str | None, TerminalError]:
    """
    Read an editable input line without scrolling the terminal.
    Args:
        redraw (Callable): Draws the input and returns the maximum scroll offset.
        consume_interrupt (InterruptConsumer): Checks for a pending interrupt
            and clears it before each poll.
    Returns:
        Result[str | None, TerminalError]: The submitted line, None on exit
            or interruption, or a terminal error.
    Effect:
        Reads keys in cbreak mode and redraws the input and transcript.
        Restores the original terminal settings on exit.
    """
    ### aquire the file descriptor for stdin ###
    fd = stdin.fileno()
    original = termios.tcgetattr(fd)

    ### user info vars ###
    text = ""
    cursor = 0
    scroll_offset = 0
    decoder = codecs.getincrementaldecoder("utf-8")("replace")

    try:
        ### enter into c break mode ###
        _configure_terminal(fd)

        ### draw the initial frame ###
        drawn = redraw(text, cursor, scroll_offset)
        if not result.is_ok(drawn):
            return drawn
        scroll_offset = min(scroll_offset, drawn.value)
        size_result = screen.get_terminal_size()
        if not result.is_ok(size_result):
            return size_result
        last_size = size_result.value

        ### the loop to catch new strokes ###
        while True:
            ### check for interruption and exit early ###
            if consume_interrupt():
                return Ok(None)

            ready, _, _ = select.select([fd], [], [], 0.1)
            if not ready:
                size_result = screen.get_terminal_size()
                if not result.is_ok(size_result):
                    return size_result
                if size_result.value != last_size:
                    last_size = size_result.value
                    drawn = redraw(text, cursor, scroll_offset)
                    if not result.is_ok(drawn):
                        return drawn
                    scroll_offset = min(scroll_offset, drawn.value)
                continue
            key = os.read(fd, 1)
            if key == b"\x1b":
                key = _read_escape_sequence(fd)

            match key:
                case b"" | b"\x03":  # EOF or Ctrl-C
                    return Ok(None)
                case b"\x04" if not text:  # Ctrl-D on an empty line
                    return Ok(None)
                case b"\r":  # Enter
                    return Ok(text)

                case b"\x04" | b"\x1b[3~":  # Ctrl-D or Delete
                    text = text[:cursor] + text[cursor + 1 :]
                case b"\x7f" | b"\x08":  # Backspace or Ctrl-H
                    if cursor:
                        text = text[: cursor - 1] + text[cursor:]
                        cursor -= 1

                case b"\x1b[D":  # Left
                    cursor = max(0, cursor - 1)
                case b"\x1b[C":  # Right
                    cursor = min(len(text), cursor + 1)
                case b"\x01" | b"\x1b[H" | b"\x1b[1~" | b"\x1b[7~" | b"\x1bOH":
                    cursor = 0  # Ctrl-A or Home
                case b"\x05" | b"\x1b[F" | b"\x1b[4~" | b"\x1b[8~" | b"\x1bOF":
                    cursor = len(text)  # Ctrl-E or End

                case b"\x0b" | b"\x1b[A":  # Ctrl-K or Up
                    scroll_offset += 1
                case b"\n" | b"\x1b[B":  # Ctrl-J or Down
                    scroll_offset = max(0, scroll_offset - 1)
                case b"\x1b[5~":  # Page Up
                    scroll_offset += 5
                case b"\x1b[6~":  # Page Down
                    scroll_offset = max(0, scroll_offset - 5)

                case _ if key.startswith(b"\x1b"):
                    pass  # Ignore unrecognized escape sequences.
                case _:
                    char = decoder.decode(key)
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
    consume_interrupt: InterruptConsumer,
) -> Result[str | None, TerminalError]:
    """
    Read an editable line and report expected terminal failures as Results.
    Args:
        redraw (Callable): Draws the input and returns the maximum scroll offset.
        consume_interrupt (InterruptConsumer): Reports and clears a pending
            interrupt so the input loop can exit successfully.
    Returns:
        Result[str | None, TerminalError]: The submitted line, None on exit
            or interruption, or a terminal error.
    Effect:
        Reads keys and temporarily changes terminal mode.
    """
    try:
        if not stdin.isatty():
            return errors.create_terminal_error(
                TerminalErrorKind.IO_FAILURE,
                "Braid requires an interactive input terminal.",
            )
        return _read_input(redraw, consume_interrupt)
    except EOFError:
        return Ok(None)
    except (OSError, ValueError, termios.error) as e:
        return errors.create_terminal_error(
            TerminalErrorKind.IO_FAILURE, f"Terminal input failed: {e}"
        )


def read_approval(
    redraw: Callable[[str, int, int], Result[int, TerminalError]],
    consume_interrupt: InterruptConsumer,
) -> Result[bool, TerminalError]:
    """
    Read a yes/no approval from the user.
    Args:
        redraw (Callable): Draws the input and returns the maximum scroll offset.
        consume_interrupt (InterruptConsumer): Reports and clears a pending
            interrupt so the input loop can exit successfully.
    Returns:
        Result[bool, TerminalError]: True for approval, False for disapproval,
            or a terminal error.
    """

    def _transform_input(text: str | None) -> bool:
        return text is not None and (text.lower() == "y")

    return result.map(read_input(redraw, consume_interrupt), _transform_input)


def with_interrupts[T](action: Callable[[InterruptConsumer], T]) -> T:
    """
    Run an action with a temporary SIGINT handler.
    Args:
        action (Callable[[InterruptConsumer], T]): The action to run with
            the interrupt consumer.
    Returns:
        T: The result of the action.
    Effect:
        Records SIGINT as a pending interrupt and restores the previous
        handler when the action returns or raises an exception.
    """
    ### create a private bool variable ###
    interrupted = False

    ### create the interrupt consumer using closure ###
    def _consume_interrupt() -> bool:
        """Return True once for any interrupts received since the last check."""
        ### declare interrupted as nonlocal so we can modify it inside the function ###
        nonlocal interrupted

        ### return early if interrupted is already False ###
        if not interrupted:
            return False

        ### otherwise we need to reset interrupted to False and return True ###
        interrupted = False

        return True

    ### create the interrupt setter ###
    def _set_interrupt(signum: int, frame: FrameType | None) -> None:
        """Mark an interrupt as pending when the terminal sends SIGINT."""
        nonlocal interrupted
        interrupted = True

    ### aquire the original signal handler for SIGINT ###
    ### & register our own handler for SIGINT ###
    original_handler = signal(SIGINT, _set_interrupt)

    ### call action with the checker ###
    try:
        return action(_consume_interrupt)
    finally:
        ## Restore the original signal handler for SIGINT ##
        signal(SIGINT, original_handler)

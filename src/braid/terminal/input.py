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
from . import errors, screen
from .model import InterruptConsumer


### ~~~ FUNCTIONS ~~~ ###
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
        size_result = screen.get_terminal_size()
        if not result.is_ok(size_result):
            return size_result
        last_size = size_result.value
        while True:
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
            return errors.create_terminal_error(
                TerminalErrorKind.IO_FAILURE,
                "Braid requires an interactive input terminal.",
            )
        return _read_input(redraw)
    except KeyboardInterrupt, EOFError:
        return Ok(None)
    except (OSError, ValueError, termios.error) as e:
        return errors.create_terminal_error(
            TerminalErrorKind.IO_FAILURE, f"Terminal input failed: {e}"
        )


def with_interrupts[T](action: Callable[[InterruptConsumer], T]) -> T:
    """
    Our own custom bracketing of a custom made regestered signal handler for SIGINT.
    Args:
        action (Callable[[InterruptConsumer], T]): A function that takes an
        InterruptConsumer and returns a value of type T.
    Returns:
        T: The result of calling action with the InterruptConsumer.
    """
    ### create a private bool variable ###
    interrupted = False

    ### create the interrupt consumer using closure ###
    def _consume_interrupt() -> bool:
        """"""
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
        """"""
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

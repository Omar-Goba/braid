### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from functools import wraps
from sys import stdout
import termios
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import TerminalError, TerminalErrorKind
from braid.fp import result, Result, Ok
from .model import TerminalSize
from . import errors


### ~~~ STATE MANAGEMENT ~~~ ###
ESCAPE = "\x1b"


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
            return errors.create_terminal_error(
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


def with_alternate_screen(
    action: Callable[[], Result[None, TerminalError]],
) -> Result[None, TerminalError]:
    """
    This function runs the terminal session for the interactive CLI. It switches to the
    alternate screen, runs the main loop, and restores the normal screen upon completion
    or interruption. It handles any errors that occur during these operations and
    returns a Result object indicating success or failure.
    Args:
        run_chat (Callable[[], Result[None, TerminalError]]): A callable that runs the
            main loop of the application and returns a Result object indicating success
            or failure.
    Returns:
        Result[None, TerminalError]: A Result object indicating success (Ok) or failure
            (Err) with a TerminalError.
    Note:
        Due to limitations in the terminal error handling, this function will prioritize
        the terminal restore error over the main loop error if both occur.
    """
    ### switch to alternate screen ###
    screen_result = use_alternate_screen()
    if not result.is_ok(screen_result):
        return screen_result

    ### run the main loop!! ###
    try:
        action_result = action()
    except KeyboardInterrupt:
        action_result = Ok(None)
    finally:
        ### restore the normal screen ###
        restore_result = restore_normal_screen()

    ### handle the result ###
    return result.bind(
        restore_result,
        lambda _: action_result,
    )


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
        return errors.create_terminal_error(
            TerminalErrorKind.IO_FAILURE, f"Cannot read terminal size: {e}"
        )

    if size.columns <= 0 or size.lines <= 0:
        return errors.create_terminal_error(
            TerminalErrorKind.INVALID_SIZE, "Terminal size must be positive integers."
        )

    return Ok((size.columns, size.lines))

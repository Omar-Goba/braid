### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Err


### ~~~ TYPES DEFINITION ~~~ ###
class TerminalErrorKind(Enum):
    INVALID_SIZE = "invalid_size"
    IO_FAILURE = "io_failure"


@dataclass(frozen=True, slots=True)
class TerminalError:
    kind: TerminalErrorKind
    message: str


### ~~~ FUNCTIONS ~~~ ###
def create_terminal_error(kind: TerminalErrorKind, message: str) -> Err[TerminalError]:
    """
    Creates a TerminalError object and wraps it in an Err result.
    Args:
        kind (TerminalErrorKind): The kind of terminal error that occurred.
        message (str): A descriptive message about the error.
    Returns:
        Err[TerminalError]: An Err result containing the TerminalError object.
    """
    return Err(TerminalError(kind=kind, message=message))

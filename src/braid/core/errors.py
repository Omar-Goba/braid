### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Err


### ~~~ TYPES DEFINITION ~~~ ###
class StartupErrorKind(Enum):
    INVALID_SETTINGS = "invalid_settings"
    ASSETS_LOAD_FAILURE = "assets_load_failure"
    CLIENT_INIT_FAILURE = "client_init_failure"
    TOOL_LOAD_FAILURE = "tool_load_failure"


class TerminalErrorKind(Enum):
    INVALID_SIZE = "invalid_size"
    IO_FAILURE = "io_failure"


@dataclass(frozen=True, slots=True)
class StartupError:
    kind: StartupErrorKind
    message: str


@dataclass(frozen=True, slots=True)
class TerminalError:
    kind: TerminalErrorKind
    message: str


### ~~~ FUNCTION DEFINITION ~~~ ###
def create_startup_error(kind: StartupErrorKind, message: str) -> Err[StartupError]:
    """
    Creates a StartupError object and wraps it in an Err result.
    Args:
        kind (StartupErrorKind): the kind of error that occurred
        message (str): A descriptive message about the error.
    Returns:
        Err[StartupError]: An Err result containing the StartupError object.
    """
    return Err(StartupError(kind=kind, message=message))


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


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

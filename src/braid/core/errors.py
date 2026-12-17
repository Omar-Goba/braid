### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Err


### ~~~ TYPES DEFINITION ~~~ ###
class ChatErrorKind(Enum):
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    API_REJECTION = "api_rejection"
    INVALID_RESPONSE = "invalid_response"
    UNEXPECTED_FAILURE = "unexpected_failure"
    MAX_TOOL_ITERATIONS = "max_tool_iterations"


class StartupErrorKind(Enum):
    INVALID_SETTINGS = "invalid_settings"
    ASSETS_LOAD_FAILURE = "assets_load_failure"
    CLIENT_INIT_FAILURE = "client_init_failure"
    TOOL_LOAD_FAILURE = "tool_load_failure"


class TerminalErrorKind(Enum):
    INVALID_SIZE = "invalid_size"
    IO_FAILURE = "io_failure"


class ToolErrorKind(Enum):
    INVALID_TOOL = "invalid_tool"
    TOOL_EXECUTION_FAILURE = "tool_execution_failure"
    TOOL_NOT_FOUND = "tool_not_found"


@dataclass(frozen=True, slots=True)
class ChatError:
    kind: ChatErrorKind
    message: str


@dataclass(frozen=True, slots=True)
class StartupError:
    kind: StartupErrorKind
    message: str


@dataclass(frozen=True, slots=True)
class TerminalError:
    kind: TerminalErrorKind
    message: str


@dataclass(frozen=True, slots=True)
class ToolError:
    kind: ToolErrorKind
    message: str


### ~~~ FUNCTION DEFINITION ~~~ ###
def create_chat_error(kind: ChatErrorKind, message: str) -> Err[ChatError]:
    """
    Creates a ChatError object and wraps it in an Err result.
    Args:
        kind (ChatErrorKind): The kind of error that occurred.
        message (str): A descriptive message about the error.
    Returns:
        Err[ChatError]: An Err result containing the ChatError object.
    """
    return Err(ChatError(kind=kind, message=message))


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


def create_tool_error(kind: ToolErrorKind, message: str) -> Err[ToolError]:
    """
    Creates a ToolError object and wraps it in an Err result.
    Args:
        kind (ToolErrorKind): The kind of tool error that occurred.
        message (str): A descriptive message about the error.
    Returns:
        Err[ToolError]: An Err result containing the ToolError object.
    """
    return Err(ToolError(kind=kind, message=message))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

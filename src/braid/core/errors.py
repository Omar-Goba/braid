### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from .result import Err


### ~~~ TYPES DEFINITION ~~~ ###
class ChatErrorKind(Enum):
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    API_REJECTION = "api_rejection"
    INVALID_RESPONSE = "invalid_response"


class StartupErrorKind(Enum):
    INVALID_SETTINGS = "invalid_settings"
    ASSETS_LOAD_FAILURE = "assets_load_failure"
    CLIENT_INIT_FAILURE = "client_init_failure"


@dataclass(frozen=True, slots=True)
class ChatError:
    kind: ChatErrorKind
    message: str


@dataclass(frozen=True, slots=True)
class StartupError:
    kind: StartupErrorKind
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


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

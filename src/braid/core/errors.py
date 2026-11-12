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


@dataclass(frozen=True, slots=True)
class ChatError:
    kind: ChatErrorKind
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


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
# None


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


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

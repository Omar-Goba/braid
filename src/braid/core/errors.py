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


@dataclass(frozen=True, slots=True)
class StartupError:
    kind: StartupErrorKind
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


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

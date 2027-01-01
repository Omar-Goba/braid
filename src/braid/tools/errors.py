### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Err


### ~~~ TYPE DEFINITION ~~~ ###
class ToolErrorKind(Enum):
    INVALID_TOOL = "invalid_tool"
    TOOL_EXECUTION_FAILURE = "tool_execution_failure"
    TOOL_NOT_FOUND = "tool_not_found"
    PERMISSION_DENIED = "permission_denied"
    INVALID_PATH = "invalid_path"


@dataclass(frozen=True, slots=True)
class ToolError:
    kind: ToolErrorKind
    message: str


### ~~~ FUNCTIONS ~~~ ###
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


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

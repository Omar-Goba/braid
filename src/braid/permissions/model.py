### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import ToolCall


### ~~~ TYPE DEFINITION ~~~ ###
class Permission(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


type PermissionMatrix = dict[str, Permission]
type DecisionCapability = Callable[[ToolCall], bool]

#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

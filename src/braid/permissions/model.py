### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import ToolCall


### ~~~ TYPE DEFINITION ~~~ ###
class Permission(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


type PermissionMatrix = dict[str, Permission]


@dataclass(frozen=True, slots=True)
class ApprovalRequest:
    tool_call: ToolCall
    respond: Callable[[bool], None]


type DecisionCapability = Callable[[ToolCall], bool]
type ApprovalPoll = Callable[[], ApprovalRequest | None]


@dataclass(frozen=True, slots=True)
class ApprovalChannel:
    decide: DecisionCapability
    poll_approval: ApprovalPoll
    close: Callable[[], None]


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

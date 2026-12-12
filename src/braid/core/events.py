### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import ToolError
from .result import Result


### ~~~ TYPES DEFINITION ~~~ ###
class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCallResult:
    call_id: str
    result: Result[Any, ToolError]


### define the sum type for conversation events ###
type ConversationEvent = Message | ToolCall | ToolCallResult

if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

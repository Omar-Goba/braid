### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import ToolCall, ToolCallResult


### ~~~ TYPE DEFINITION ~~~ ###
class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


### define the sum type for conversation events ###
type ConversationEvent = Message | ToolCall | ToolCallResult

### ~~~ FUNCTIONS ~~~ ###
# None

if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

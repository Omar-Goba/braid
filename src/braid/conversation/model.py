### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core.config import Configuration
from .events import ConversationEvent
from braid.tools import ToolCall


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class State:
    config: Configuration
    events: tuple[ConversationEvent, ...]
    usage: Usage | None = None
    prev_state: State | None = None


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    tools: list[ToolCall]
    input_tokens: int
    output_tokens: int


### ~~~ FUNCTIONS ~~~ ###
# None

if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

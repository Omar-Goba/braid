### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###
from .events import ConversationEvent
from braid.tools import ToolCall


### ~~~ TYPE DEFINITION ~~~ ###
class Model(StrEnum):
    SOL = "gpt-5.6-sol"
    TERRA = "gpt-5.6-terra"
    LUNA = "gpt-5.6-luna"
    OSS = "gpt-oss:20b"


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    model: Model = Model.LUNA
    temperature: float = 0.0


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class State:
    config: GenerationConfig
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

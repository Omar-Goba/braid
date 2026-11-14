### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### TYPE DEFINTIONS ###
@dataclass(frozen=True, slots=True)
class Size:
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class Draft:
    text: str
    cursor: int


class KeyCode(Enum):
    BACKSPACE = "backspace"
    DELETE = "delete"
    LEFT = "left"
    RIGHT = "right"
    HOME = "home"
    END = "end"
    SUBMIT = "submit"
    END_OF_INPUT = "end_of_input"
    QUIT = "quit"


@dataclass(frozen=True, slots=True)
class Insert:
    text: str


@dataclass(frozen=True, slots=True)
class Scroll:
    row: int


type Key = KeyCode | Insert | Scroll


@dataclass(frozen=True, slots=True)
class Decoder:
    pending_utf8: bytes
    pending_escape: bytes


@dataclass(frozen=True, slots=True)
class Throbber:
    frames: tuple[str, ...]
    interval: int


@dataclass(frozen=True, slots=True)
class TerminalAssets:
    banner: str
    user_marker: str
    assistant_marker: str
    throbber: Throbber

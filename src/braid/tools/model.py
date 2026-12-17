### ~~~ GLOBAL IMPORTS ~~~ ###
from typing import Callable, Any
from dataclasses import dataclass


### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core.errors import ToolError
from braid.fp import Result


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    func: Callable[..., Any]
    declaration: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCallResult:
    call_id: str
    result: Result[Any, ToolError]


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

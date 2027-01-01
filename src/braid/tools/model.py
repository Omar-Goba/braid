### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import ToolError
from braid.fp import Result


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    func: Callable[..., Any]
    declaration: dict[str, Any]
    workspace_params: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCallResult:
    call_id: str
    result: Result[Any, ToolError]


type ToolRunner = Callable[[ToolCall], ToolCallResult]

#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

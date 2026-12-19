### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable, Sequence
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import ToolCall, ToolCallResult
from braid.conversation import State, Reply
from braid.llm import LLMError
from braid.fp import Result
from .errors import AgentError

### ~~~ TYPE DEFINITION ~~~ ###
type ReplyCapability = Callable[[State], Result[Reply, LLMError]]

type ToolsCapability = Callable[[Sequence[ToolCall]], tuple[ToolCallResult, ...]]

type Agent = Callable[[State, str], Result[State, AgentError]]


@dataclass(frozen=True, slots=True)
class SessionCapabilities:
    """
    This is a product type that represents the capabilities that are invariant for the
    duration of a session.
    """

    request_reply: ReplyCapability
    execute_tools: ToolsCapability


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

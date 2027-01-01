### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable, Sequence
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.permissions import DecisionCapability
from braid.tools import ToolCall, ToolCallResult
from braid.conversation import State, Reply
from braid.llm import LLMError
from braid.fp import Result
from .errors import AgentError

### ~~~ TYPE DEFINITION ~~~ ###
### Session invariant capabilities ###
type ReplyCapability = Callable[[State], Result[Reply, LLMError]]
type ToolsCapability = Callable[[Sequence[ToolCall]], tuple[ToolCallResult, ...]]
type Agent = Callable[[TurnCapabilities, State, str], Result[State, AgentError]]

### Turn invariant capabilities ###
type CancellationCheck = Callable[[], bool]
type AgentInvocation = Callable[[], Result[State, AgentError]]

### Factory for both session and turn capabilties ###
type ToolsCapabilityFactory = Callable[[DecisionCapability], ToolsCapability]


### Product types for capabilities ###
@dataclass(frozen=True, slots=True)
class SessionCapabilities:
    """
    This is a product type that represents the capabilities that are invariant for the
    duration of a session.
    """

    request_reply: ReplyCapability
    tools_factory: ToolsCapabilityFactory


@dataclass(frozen=True, slots=True)
class TurnCapabilities:
    """
    This is a product type that represents the capabilities that are invariant for the
    duration of a turn.
    """

    is_cancelled: CancellationCheck
    decide: DecisionCapability


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

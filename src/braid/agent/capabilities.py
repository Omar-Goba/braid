### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable, Sequence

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

if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

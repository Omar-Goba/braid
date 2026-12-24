### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.llm import LLMError
from braid.fp import Err


### ~~~ TYPE DEFINITION ~~~ ###
class AgentErrorKind(Enum):
    LLM_FAILURE = "llm_failure"
    MAX_TOOL_ITERATIONS = "max_tool_iterations"
    UNEXPECTED_FAILURE = "unexpected_failure"
    CANCELLATION = "cancellation"
    SHUTDOWN_TIMEOUT = "shutdown_timeout"


@dataclass(frozen=True, slots=True)
class AgentError:
    """Failure that ends a turn or prevents its worker from starting.

    Attributes:
        kind: Category of the agent failure.
        message: Description shown to the caller.
        cause: Original model error when a request failed.
    """

    kind: AgentErrorKind
    message: str
    cause: LLMError | None = None


### ~~~ FUNCTIONS ~~~ ###
def create_agent_error(
    kind: AgentErrorKind, message: str, *, cause: LLMError | None = None
) -> Err[AgentError]:
    """Wraps a turn failure in an Err.

    Args:
        kind: Category of the agent failure.
        message: Description of the failure.
        cause: Original model error, if any.

    Returns:
        The agent error wrapped in an Err.
    """
    return Err(AgentError(kind=kind, message=message, cause=cause))

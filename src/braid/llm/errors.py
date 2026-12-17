### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import Enum

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Err


### ~~~ TYPE DEFINITION ~~~ ###
class LLMErrorKind(Enum):
    CONNECTION = "connection"
    TIMEOUT = "timeout"
    API_REJECTION = "api_rejection"
    INVALID_RESPONSE = "invalid_response"


@dataclass(frozen=True, slots=True)
class LLMError:
    """Failure while preparing, sending or interpreting a model request."""

    kind: LLMErrorKind
    message: str


### ~~~ FUNCTIONS ~~~ ###
def create_llm_error(kind: LLMErrorKind, message: str) -> Err[LLMError]:
    """Wraps a model request failure in an Err.

    Args:
        kind: Category of the request failure.
        message: Description of the failure.

    Returns:
        The model error wrapped in an Err.
    """
    return Err(LLMError(kind=kind, message=message))

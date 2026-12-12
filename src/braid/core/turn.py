### GLOBAL IMPORTS ###
from dataclasses import dataclass
from typing import Any

### LOCAL IMPORTS ###
from .state import State, Role, Usage, append_message
from .errors import ToolError
from .result import Result

### STATE MANAGEMENT ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    args: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ToolCallResult:
    call_id: str
    result: Result[Any, ToolError]


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    tools: list[ToolCall]
    input_tokens: int
    output_tokens: int


### ~~~ FUNCTIONS ~~~ ###
def prepare_turn(state: State, prompt: str) -> State:
    """
    Prepares a new turn in the conversation by appending the user prompt to the
    Args:
        stat (State): The current state of the conversation.
        prompt (str): The user prompt to append.
    Returns:
        new_state (State): The updated state with the new user prompt.
    """
    new_state = append_message(
        content=prompt,
        role=Role.USER,
        state=state,
    )
    return new_state


def complete_turn(state: State, reply: Reply) -> State:
    """
    Completes the current turn in the conversation by appending the LLM's response to
    the
    Args:
        state (State): The current state of the conversation.
        reply (Reply): The LLM's response containing the text, input tokens, and output
            tokens.
    Returns:
        new_state (State): The updated state with the LLM's response appended.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` AND `request_reply` to have been called before this
        stage.
        > this is subject to change when we do tool calls
    """
    ### update the state with the response ###
    new_state = append_message(
        content=reply.text,
        role=Role.ASSISTANT,
        usage=Usage(
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
        ),
        state=state,
    )
    return new_state


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

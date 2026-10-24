### ~~~ GLOBAL IMPORTS ~~~ ###
from __future__ import annotations
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###
from .config import Configuration

### ~~~ STATE MANAGEMENT ~~~ ###
DEFAULT_SYSTEM_PROMPT_PATH = "./axl/system-prompt.md"
DEFUALT_MODEL_NAME = "gpt-5.6-luna"
DEFUALT_TEMPERATURE = 0.0


### ~~~ TYPES DEFINITION ~~~ ###
class Role(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class State:
    config: Configuration
    message: Message
    usage: Usage | None = None
    prev_state: State | None = None


### ~~~ FUNCTIONS ~~~ ###
def init_state(
    config: Configuration,
    system_prompt: str,
) -> State:
    """
    Initializes the state with the provided configuration, and system prompt.
    Args:
        config (Configuration): The configuration object containing model settings.
        system_prompt (str): The system prompt to initialize the conversation.
    Returns:
        State: The initial state of the conversation.
    """
    state = State(
        config=config,
        message=Message(role=Role.SYSTEM, content=system_prompt),
        usage=None,
        prev_state=None,
    )

    return state


def append_state(
    state: State,
    message: Message,
    *,
    usage: Usage | None = None,
    config: Configuration | None = None,
) -> State:
    """
    Simple function that appends one extra state at the end of the current
    state chain.
    Args:
        state (State): the latest state we have reached so far
        message (Message): the actual message
        config (Configuration|None): optional configs to switch models mid convo
    Returns:
        new_state (State): the new state linked
    """
    new_state = State(
        config=config if config is not None else state.config,
        usage=usage,
        message=message,
        prev_state=state,
    )

    return new_state


def append_message(
    state: State,
    content: str,
    role: Role,
    *,
    usage: Usage | None = None,
    config: Configuration | None = None,
) -> State:
    """
    same as the above one but this one is more user friendly by handling the
    construction of the message object itself.
    Args:
        state (State): the latest state we have reached so far
        content (str): the actual string
        role (Role): the role responsible for this string
        config (Configuration|None): optional configs to switch models mid convo
    Returns:
        new_state (State): the new state linked
    """
    return append_state(
        state=state,
        message=Message(content=content, role=role),
        usage=usage,
        config=config,
    )


def iter_states(state: State) -> Iterator[State]:
    """
    This function iterates through the state chain and yields the states in reverse
    order (from latest to earliest).
    Args:
        state (State): the current latest state
    Yields:
        State: each state in the chain, starting from the latest and going backwards
    """
    current_state = state
    while current_state is not None:
        yield current_state
        current_state = current_state.prev_state


def get_conversation(state: State) -> list[dict]:
    """
    This function recovers the entire log of messages given a state
    Args:
        state (State): the current latest state
    Returns:
        messages (list[dict]): the actual conversation but in vanila types
    """
    reversed_messages: list[dict] = []
    for s in iter_states(state):
        reversed_messages.append(
            {
                "role": s.message.role.value,
                "content": s.message.content,
            }
        )

    return list(reversed(reversed_messages))


if __name__ == "__main__":
    state_0 = init_state()
    state_1 = append_message(state=state_0, content="hello", role=Role.USER)
    print(get_conversation(state_1))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from .config import Configuration
from .events import Role, Message, ConversationEvent

### ~~~ STATE MANAGEMENT ~~~ ###
DEFAULT_SYSTEM_PROMPT_PATH = "./axl/system-prompt.md"
DEFUALT_MODEL_NAME = "gpt-5.6-luna"
DEFUALT_TEMPERATURE = 0.0


### ~~~ TYPES DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class State:
    config: Configuration
    events: tuple[ConversationEvent, ...]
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
    ### system prompt always produces one event ###
    state = State(
        config=config,
        events=(Message(role=Role.SYSTEM, content=system_prompt),),
        usage=None,
        prev_state=None,
    )

    return state


def append_new_state(
    state: State,
    events: Sequence[ConversationEvent],
    *,
    usage: Usage | None = None,
    config: Configuration | None = None,
) -> State:
    """
    Appends a new state with the provided events, usage, and optional configuration.
    Args:
        state (State): the latest state we have reached so far
        events (tuple[ConversationEvent]): the new events to append
        config (Configuration|None): optional configs to switch models mid convo
    Returns:
        new_state (State): the new state linked
    """
    ### skip if no new events are provided ###
    if len(events) == 0:
        return state  # TODO: a change in config or usuage gets discarded

    new_state = State(
        config=config if config is not None else state.config,
        usage=usage,
        events=tuple(events),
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
    return append_new_state(
        state=state,
        events=[Message(content=content, role=role)],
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
    current_state: State | None = state
    while current_state is not None:
        yield current_state
        current_state = current_state.prev_state


def get_events(state: State) -> list[ConversationEvent]:
    """
    This function recovers the entire log of messages given a state
    Args:
        state (State): the current latest state
    Returns:
        list[ConversationEvent]: a list of all conversation events in chronological
        order
    Note:
        No Serialization is done here
    """
    list_of_state: list[State] = list(iter_states(state))[::-1]
    list_of_events: list[ConversationEvent] = [
        event for state in list_of_state for event in state.events
    ]

    return list_of_events


def get_conversation(state: State) -> list[Message]:
    """
    This function recovers the entire log of messages given a state
    Args:
        state (State): the current latest state
    Returns:
        list[Message]: a list of all messages in chronological order
    Note:
        This function filters out any events that are not messages or do not have the
        role of USER or ASSISTANT.
    """
    list_of_events: list[ConversationEvent] = get_events(state)
    list_of_messages: list[Message] = [
        event
        for event in list_of_events
        if isinstance(event, Message) and event.role in {Role.USER, Role.ASSISTANT}
    ]

    return list_of_messages


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

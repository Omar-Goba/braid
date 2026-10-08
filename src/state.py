### ~~~ GLOBAL IMPORTS ~~~ ###
from __future__ import annotations
from dataclasses import dataclass
from dotenv import load_dotenv
from openai import OpenAI
from pathlib import Path
from enum import StrEnum
import os

### ~~~ LOCAL IMPORTS ~~~ ###
# None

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


class Model(StrEnum):
    SOL = "gpt-5.6-sol"
    TERRA = "gpt-5.6-terra"
    LUNA = "gpt-5.6-luna"


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class Configuration:
    model: Model = Model.LUNA
    temperature: float = 0.0


@dataclass(frozen=True, slots=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True, slots=True)
class State:
    config: Configuration
    client: OpenAI
    message: Message
    usage: Usage | None = None
    prev_state: State | None = None


### ~~~ FUNCTIONS ~~~ ###
def init_state() -> State:
    """
    Provides the inital state
    Args:
        None
    Returns:
        initial_state (State): the initial state
    """

    ### load up the dotenv first ###
    load_dotenv()
    base_url: str = os.getenv("LLM_BASE_URL", "")
    api_key: str = os.getenv("LLM_API_KEY", "")
    if not (base_url or api_key):
        raise ValueError(
            "Critical Env Error: either `LLM_BASE_URL` or `LLM_API_KEY` is missing"
        )

    ### setup the openAi cleint ###
    client: OpenAI = OpenAI(base_url=base_url, api_key=api_key)

    ### finally the configs ###
    model_name: Model = Model(os.getenv("MODEL_NAME", DEFUALT_MODEL_NAME))
    temperature: float = float(os.getenv("TEMPERATURE", DEFUALT_TEMPERATURE))
    config: Configuration = Configuration(model=model_name, temperature=temperature)

    ### load up the system prompt ###
    system_prompt_path: Path = Path(
        os.getenv(
            "SYSTEM_PROMPT_PATH",
            DEFAULT_SYSTEM_PROMPT_PATH,
        )
    )
    if not system_prompt_path.is_file():
        raise FileNotFoundError(
            f"Expected a file, but path does not exist or is a directory: '{system_prompt_path}'"
        )
    system_prompt: str = ""
    with open(system_prompt_path, "r") as f:
        system_prompt = f.read()
    message: Message = Message(role=Role.SYSTEM, content=system_prompt)

    return State(
        message=message,
        client=client,
        config=config,
        prev_state=None,
    )


def append_state(
    state: State,
    message: Message,
    *,
    usage: Usage | None = None,
    config: Configuration | None = None,
    client: OpenAI | None = None,
) -> State:
    """
    Simple function that appends one extra state at the end of the current
    state chain.
    Args:
        state (State): the latest state we have reached so far
        message (Message): the actual message
        config (Configuration|None): optional configs to switch models mid convo
        client (OpenAI | None): optional client for switching api keys mid convo
    Returns:
        new_state (State): the new state linked
    """
    new_state = State(
        config=config if config is not None else state.config,
        client=client if client is not None else state.client,
        usage=usage if usage is not None else state.usage,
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
    client: OpenAI | None = None,
) -> State:
    """
    same as the above one but this one is more user friendly by handling the
    construction of the message object itself.
    Args:
        state (State): the latest state we have reached so far
        content (str): the actual string
        role (Role): the role responsible for this string
        config (Configuration|None): optional configs to switch models mid convo
        client (OpenAI | None): optional client for switching api keys mid convo
    Returns:
        new_state (State): the new state linked
    """
    return append_state(
        state=state,
        message=Message(content=content, role=role),
        usage=usage,
        config=config,
        client=client,
    )


def get_conversation(state: State) -> list[dict]:
    """
    This function recovers the entire log of messages given a state
    Args:
        state (State): the current latest state
    Returns:
        messages (list[dict]): the actual conversation but in vanila types
    """

    ### define the conversion function ###
    def convert_from_message_to_dict(message: Message) -> dict:
        """
        super simple method that converts from the dataclass to dict
        Args:
            message (Message): takes a single dataclass instance of type message
        Returns:
            (dic): the regular dict
        """
        return {"content": message.content, "role": str(message.role)}

    ### init the initial log ###
    initial_message_log = []

    ### define the recurrsive method ###
    def get_messages_recursively(state: State, cur_messages: list[dict]) -> list[dict]:
        """
        a recursive implementation of the same func
        Args:
            state (state): the current state
            cur_messages (list[dict]): the current list of Messages
        Returns:
            prev_messages (list[dict]): one prepended message
        """
        ### do the prepend ###
        prev_messages: list[dict] = [
            convert_from_message_to_dict(state.message)
        ] + cur_messages

        ### base case ###
        if state.prev_state is None:
            return prev_messages

        ### recursive call ###
        return get_messages_recursively(state.prev_state, prev_messages)

    return get_messages_recursively(state, initial_message_log)


if __name__ == "__main__":
    state_0 = init_state()
    state_1 = append_message(state=state_0, content="hello", role=Role.USER)
    print(get_conversation(state_1))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

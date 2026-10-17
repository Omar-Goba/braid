### ~~~ GLOBAL IMPORTS ~~~ ###
from __future__ import annotations
from dataclasses import dataclass, asdict
from dotenv import load_dotenv
from openai import OpenAI
from pathlib import Path
from enum import StrEnum
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from .config import Configuration
from ..effects import startup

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
    client: OpenAI
    message: Message
    usage: Usage | None = None
    prev_state: State | None = None


### ~~~ FUNCTIONS ~~~ ###
def init_state() -> State:
    """"""
    ### 1. Read settings ###
    settings: dict = startup.read_settings()

    ### 2. parse the settings ###
    connection_settings, assets_paths, config = startup.parse_settings(settings)

    ### 3. Load all the assets ###
    assets = startup.Assets(
        **{
            key.replace("_path", ""): startup.load_asset(value)
            for key, value in asdict(assets_paths).items()
        }
    )

    ### 4. create the client ###
    client: OpenAI = startup.create_client(connection_settings)

    ### 5. Finally create the initial state ###
    state = State(
        config=config,
        client=client,
        message=Message(role=Role.SYSTEM, content=assets.system_prompt),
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

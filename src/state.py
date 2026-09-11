### GLOBAL IMPORTS ###
from dataclasses import dataclass
from dotenv import load_dotenv
from openai import OpenAI
import os

### LOCAL IMPORTS ###
# None

### STATE MANAGEMENT ###
# None

### TYPES DEFINITION ###


@dataclass(frozen=True, slots=True)
class Message:
    role: str
    content: str


@dataclass(frozen=True, slots=True)
class Messages:
    messages: tuple[Message, ...] = ()


@dataclass(frozen=True, slots=True)
class State:
    messages: Messages
    client: OpenAI
    prev_state: State | None = None


### FUNCTIONS ###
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

    ### setup an empty message log ####
    messages: Messages = Messages()

    return State(messages=messages, client=client, prev_state=None)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

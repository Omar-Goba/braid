### ~~~ GLOBAL IMPORTS ~~~ ###
from _typeshed import structseq
from dataclasses import dataclass
from dotenv import dotenv_values
from enum import StrEnum
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core import state as st

### ~~~ STATE MANAGEMENT ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
class Model(StrEnum):
    SOL = "gpt-5.6-sol"
    TERRA = "gpt-5.6-terra"
    LUNA = "gpt-5.6-luna"


@dataclass(frozen=True, slots=True)
class ConnectionSettings:
    base_url: str
    api_key: str


@dataclass(frozen=True, slots=True)
class TerminalAssetsPaths:
    banner_path: str
    user_marker_path: str
    assistant_marker_path: str


@dataclass(frozen=True, slots=True)
class TerminalAssets:
    banner: str
    user_marker: str
    assistant_marker: str


@dataclass(frozen=True, slots=True)
class Configuration:
    model: Model = Model.LUNA
    temperature: float = 0.0


### ~~~ FUNCTION DEFINITION ~~~ ###
def read_settings(dotenv_path: str | None = None) -> dict:
    """"""
    file_settings = dotenv_values(dotenv_path if dotenv_path is not None else ".env")
    return {**file_settings, **os.environ}


def parse_settings(
    settings: dict,
) -> tuple[ConnectionSettings, TerminalAssetsPaths, Configuration]:
    """"""
    ### 1. validate the connection settings ###
    if not (base_url := settings.get("LLM_BASE_URL")):
        raise ValueError("Missing LLM_BASE_URL in settings")
    if not (api_key := settings.get("LLM_API_KEY")):
        raise ValueError("Missing LLM_API_KEY in settings")
    connection_settings = ConnectionSettings(base_url=base_url, api_key=api_key)

    ### 2. validate the terminal assets paths ###
    banner_path = settings.get("BANNER_PATH", "./axl/banner.txt")
    user_marker_path = settings.get("USER_MARKER_PATH", "./axl/user-ps.txt")
    assistant_marker_path = settings.get(
        "ASSISTANT_MARKER_PATH", "./axl/assistant-ps.txt"
    )
    terminal_assets_paths = TerminalAssetsPaths(
        banner_path=banner_path,
        user_marker_path=user_marker_path,
        assistant_marker_path=assistant_marker_path,
    )

    ### 3. validate the configuration ###
    model_name = settings.get("MODEL_NAME", "gpt-5.6-luna")
    try:
        model = Model(model_name)
    except ValueError:
        raise ValueError(f"Invalid MODEL_NAME: {model_name}")
    temperature = float(settings.get("TEMPERATURE", 0.0))
    configuration = Configuration(model=model, temperature=temperature)

    return (
        connection_settings,
        terminal_assets_paths,
        configuration,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

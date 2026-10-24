### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass, asdict
from dotenv import dotenv_values
from openai import OpenAI
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core.config import Configuration, Model
from ..core.state import State, init_state
from ..effects.assets import (
    Assets,
    AssetsPaths,
    parse_assets_paths,
    load_assets,
)

### ~~~ STATE MANAGEMENT ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class ConnectionSettings:
    base_url: str
    api_key: str


@dataclass(frozen=True, slots=True)
class Settings:
    connection: ConnectionSettings
    assets_paths: AssetsPaths
    configuration: Configuration


@dataclass(frozen=True, slots=True)
class StartupResources:
    state: State
    client: OpenAI
    assets: Assets


### ~~~ FUNCTION DEFINITION ~~~ ###
def read_settings(dotenv_path: str | None = None) -> dict:
    """
    Reads settings from a .env file and environment variables.
    Args:
        dotenv_path (str | None): Path to the .env file. If None, defaults to ".env".
    Returns:
        dict: A dictionary containing the combined settings from the .env file and
        environment variables.
    """
    file_settings = dotenv_values(dotenv_path if dotenv_path is not None else ".env")
    return {**file_settings, **os.environ}


def parse_settings(
    settings: dict,
) -> Settings:
    """
    Parses the settings dictionary and returns structured configuration objects. This
    function just parses the settings and does not perform any I/O operations.
    Furthermore it does not validate the existence of files or the correctness of the
    settings. It does the following:
    1. Validates the connection settings.
    2. Validates the assets paths.
    3. Validates the configuration.
    Args:
        settings (dict): A dictionary containing the settings to be parsed.
    Returns:
        Settings: An object containing the parsed connection settings, assets paths,
        and configuration.
    Raises:
        ValueError: If any required setting is missing or invalid.
    """
    ### 1. validate the connection settings ###
    if not (base_url := settings.get("LLM_BASE_URL")):
        raise ValueError("Missing LLM_BASE_URL in settings")
    if not (api_key := settings.get("LLM_API_KEY")):
        raise ValueError("Missing LLM_API_KEY in settings")
    connection_settings = ConnectionSettings(base_url=base_url, api_key=api_key)

    ### 2. validate the assets paths ###
    assets_paths = parse_assets_paths(settings)

    ### 3. validate the configuration ###
    model_name = settings.get("MODEL_NAME", "gpt-5.6-luna")
    try:
        model = Model(model_name)
    except ValueError:
        raise ValueError(f"Invalid MODEL_NAME: {model_name}")
    temperature = float(settings.get("TEMPERATURE", 0.0))
    configuration = Configuration(model=model, temperature=temperature)

    return Settings(
        connection=connection_settings,
        assets_paths=assets_paths,
        configuration=configuration,
    )


def create_client(connection_settings: ConnectionSettings) -> OpenAI:
    """
    Creates an OpenAI client using the provided connection settings.
    Args:
        connection_settings (ConnectionSettings): The connection settings containing
        the base URL and API key.
    Returns:
        OpenAI: An instance of the OpenAI client.
    """
    return OpenAI(
        base_url=connection_settings.base_url, api_key=connection_settings.api_key
    )


def bootstrap() -> StartupResources:
    """
    Bootstraps the application by performing the following steps:
    1. Reads settings from the .env file and environment variables.
    2. Parses the settings into structured configuration objects.
    3. Loads all the assets from the specified paths.
    4. Creates an OpenAI client using the connection settings.
    5. Initializes the state with the configuration, client, and system prompt.
    Returns:
        StartupResources: An object containing the initialized state, OpenAI client,
        and loaded assets.
    Raises:
        ValueError: If any required setting is missing or invalid.
        FileNotFoundError: If any asset file does not exist.
        IOError: If there is an error reading any asset file.
    """
    ### 1. Read settings ###
    settings: dict = read_settings()

    ### 2. parse the settings ###
    connection_settings, assets_paths, config = parse_settings(settings)

    ### 3. load the assets ###
    assets = load_assets(assets_paths)

    ### 4. create the client ###
    client: OpenAI = create_client(connection_settings)

    ### 5. initialize the state ###
    state: State = init_state(
        config=config,
        system_prompt=assets.system_prompt,
    )

    return StartupResources(
        state=state,
        client=client,
        assets=assets,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

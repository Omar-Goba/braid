### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass, asdict
from dotenv import dotenv_values
from openai import OpenAI
from pathlib import Path
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core.config import Configuration, Model
from ..core.state import State, init_state

### ~~~ STATE MANAGEMENT ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class ConnectionSettings:
    base_url: str
    api_key: str


@dataclass(frozen=True, slots=True)
class AssetsPaths:
    banner_path: Path
    user_marker_path: Path
    assistant_marker_path: Path
    system_prompt_path: Path


@dataclass(frozen=True, slots=True)
class Assets:
    banner: str
    user_marker: str
    assistant_marker: str
    system_prompt: str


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


def parse_path(settings: dict, key: str, default: str) -> Path:
    """
    Parses a path from the settings dictionary. If the key is not present, it uses the
    default value. If the value is absent or blank, it raises a ValueError.
    Args:
        settings (dict): A dictionary containing the settings.
        key (str): The key to look for in the settings.
        default (str): The default value to use if the key is not present.
    Returns:
        pathlib.Path: A Path object representing the parsed path.
    """
    ### check if the key exists in the settings ###
    if key not in settings:
        return Path(default)

    ### get the value from settings ###
    value = settings[key]

    ### check if the value is absent or is blank ###
    if not value or value.strip() == "":
        raise ValueError(f"Invalid value for {key}: {value}")

    ### return the Path object ###
    return Path(value)


def parse_settings(
    settings: dict,
) -> tuple[ConnectionSettings, AssetsPaths, Configuration]:
    """
    Parses the settings dictionary and returns structured configuration objects. This
    function just parses the settings and does not perform any I/O operations.
    Furthermore it does not validate the existence of files or the correctness of the
    settings. It does the following:
    1. Validates the connection settings (base URL and API key).
    2. Validates the assets paths (banner, user marker, assistant marker).
    3. Validates the configuration (model name and temperature).
    Args:
        settings (dict): A dictionary containing the settings to be parsed.
    Returns:
        tuple: A tuple containing:
            - ConnectionSettings: The connection settings.
            - AssetsPaths: The paths to the terminal assets.
            - Configuration: The configuration settings.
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
    ## 2.1. define the specifications for the assets paths ##
    assets_paths_specifications = {
        "banner_path": ("BANNER_PATH", "./axl/banner.txt"),
        "user_marker_path": ("USER_MARKER_PATH", "./axl/user-marker.txt"),
        "assistant_marker_path": (
            "ASSISTANT_MARKER_PATH",
            "./axl/assistant-marker.txt",
        ),
        "system_prompt_path": ("SYSTEM_PROMPT_PATH", "./axl/system-prompt.md"),
    }
    transformered_assets_paths_specifications = {
        key: parse_path(settings, env_var, default_path)
        for key, (env_var, default_path) in assets_paths_specifications.items()
    }
    assets_paths = AssetsPaths(**transformered_assets_paths_specifications)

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
        assets_paths,
        configuration,
    )


def load_asset(asset_path: Path):
    """
    Loads the content of an asset file.
    Args:
        asset_path (Path): The path to the asset file.
    Returns:
        str: The content of the asset file.
    Raises:
        FileNotFoundError: If the asset file does not exist.
        IOError: If there is an error reading the asset file.
    """
    if not asset_path.exists():
        raise FileNotFoundError(f"Asset file not found: {asset_path}")
    try:
        with open(asset_path, "r", encoding="utf-8") as f:
            return f.read()
    except IOError as e:
        raise IOError(f"Error reading asset file {asset_path}: {e}")


def create_client(connection_settings: ConnectionSettings):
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


def bootstrap() -> tuple[State, Assets]:
    """
    Bootstraps the application by performing the following steps:
    1. Reads settings from the .env file and environment variables.
    2. Parses the settings into structured configuration objects.
    3. Loads all the assets from the specified paths.
    4. Creates an OpenAI client using the connection settings.
    5. Initializes the state with the configuration, client, and system prompt.
    Returns:
        tuple: A tuple containing:
            - State: The initialized state of the application.
            - Assets: The loaded assets.
    Raises:
        ValueError: If any required setting is missing or invalid.
        FileNotFoundError: If any asset file does not exist.
        IOError: If there is an error reading any asset file.
    """
    ### 1. Read settings ###
    settings: dict = read_settings()

    ### 2. parse the settings ###
    connection_settings, assets_paths, config = parse_settings(settings)

    ### 3. Load all the assets ###
    assets = Assets(
        **{
            key.replace("_path", ""): load_asset(value)
            for key, value in asdict(assets_paths).items()
        }
    )

    ### 4. create the client ###
    client: OpenAI = create_client(connection_settings)

    ### 5. initialize the state ###
    state: State = init_state(
        config=config, client=client, system_prompt=assets.system_prompt
    )

    return state, assets


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

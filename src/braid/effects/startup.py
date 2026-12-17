### ~~~ GLOBAL IMPORTS ~~~ ###
from dotenv import dotenv_values
from openai import OpenAI
import math
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core import (
    errors,
    StartupError,
    StartupErrorKind,
    Configuration,
    Model,
)
from braid.conversation import State, state as history
from braid.core.config import (
    ConnectionSettings,
    Settings,
)
from .assets import (
    Assets,
    parse_assets_paths,
    load_assets,
)
from braid.tools import Tool, ToolError, registry
from braid.fp import result, Result, Ok


### ~~~ FUNCTION DEFINITION ~~~ ###
def read_settings(dotenv_path: str | None = None) -> Result[dict, StartupError]:
    """
    Reads settings from a .env file and environment variables.
    Args:
        dotenv_path (str | None): Path to the .env file. If None, defaults to ".env".
    Returns:
        Result[dict, StartupError]: The combined settings or a read error.
    """
    try:
        file_settings = dotenv_values(
            dotenv_path if dotenv_path is not None else ".env"
        )
        return Ok({**file_settings, **os.environ})
    except (OSError, ValueError, UnicodeError) as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Unable to read settings: {e}",
        )


def parse_settings(
    settings: dict,
) -> Result[Settings, StartupError]:
    """
    Parses the settings dictionary and returns structured configuration objects. This
    function just parses the settings and does not perform any I/O operations.
    It does not check whether asset files exist. It does the following:
    1. Validates the connection settings.
    2. Validates the assets paths.
    3. Validates the configuration.
    Args:
        settings (dict): A dictionary containing the settings to be parsed.
    Returns:
        Settings: An object containing the parsed connection settings, assets paths,
        and configuration.
    """
    ### 1. validate the connection settings ###
    base_url = settings.get("LLM_BASE_URL")
    if not isinstance(base_url, str) or not base_url.strip():
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="Missing LLM_BASE_URL in settings",
        )
    api_key = settings.get("LLM_API_KEY")
    if not isinstance(api_key, str) or not api_key.strip():
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="Missing LLM_API_KEY in settings",
        )
    connection_settings = ConnectionSettings(base_url=base_url, api_key=api_key)

    ### 2. validate the assets paths ###
    assets_paths_result = parse_assets_paths(settings)
    if not result.is_ok(assets_paths_result):
        return assets_paths_result
    assets_paths = assets_paths_result.value

    ### 3. validate the configuration ###
    model_name = settings.get("MODEL_NAME", "gpt-5.6-luna")
    try:
        model = Model(model_name)
    except ValueError, TypeError:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Invalid MODEL_NAME: {model_name}",
        )
    try:
        temperature = float(settings.get("TEMPERATURE", 0.0))
    except ValueError, TypeError, OverflowError:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="TEMPERATURE must be a finite number.",
        )
    if not math.isfinite(temperature):
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="TEMPERATURE must be a finite number.",
        )
    configuration = Configuration(model=model, temperature=temperature)

    return Ok(
        Settings(
            connection=connection_settings,
            assets_paths=assets_paths,
            configuration=configuration,
        )
    )


def create_client(
    connection_settings: ConnectionSettings,
) -> Result[OpenAI, StartupError]:
    """
    Creates an OpenAI client using the provided connection settings.
    Args:
        connection_settings (ConnectionSettings): The connection settings containing
        the base URL and API key.
    Returns:
        OpenAI: An instance of the OpenAI client.
    """
    try:
        return Ok(
            OpenAI(
                base_url=connection_settings.base_url,
                api_key=connection_settings.api_key,
            )
        )
    except Exception as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.CLIENT_INIT_FAILURE,
            message=f"Failed to initialize OpenAI client: {str(e)}",
        )


def bootstrap() -> Result[tuple[State, OpenAI, Assets, list[Tool]], StartupError]:
    """
    Bootstraps the application by performing the following steps:
    1. Reads settings from the .env file and environment variables.
    2. Parses the settings into structured configuration objects.
    3. Loads all the assets from the specified paths.
    4. Creates an OpenAI client using the connection settings.
    5. Initializes the state with the configuration, client, and system prompt.
    Returns:
        tuple[State, OpenAI, Assets]: A tuple containing the initialized state,
        the OpenAI client, and the loaded assets.
    """
    ### 1. Read settings ###
    raw_settings_result = read_settings()
    if not result.is_ok(raw_settings_result):
        return raw_settings_result
    raw_settings = raw_settings_result.value

    ### 2. parse the settings ###
    settings_result: Result[Settings, StartupError] = parse_settings(raw_settings)
    if not result.is_ok(settings_result):
        return settings_result
    settings: Settings = settings_result.value

    ### 3. load the assets ###
    assets_results: Result[Assets, StartupError] = load_assets(settings.assets_paths)
    if not result.is_ok(assets_results):
        return assets_results
    assets: Assets = assets_results.value

    ### 4. create the client ###
    client_result: Result[OpenAI, StartupError] = create_client(settings.connection)
    if not result.is_ok(client_result):
        return client_result
    client: OpenAI = client_result.value

    ### 5. initialize the state ###
    state_result: Result[State, StartupError] = (
        Ok(  # Never fails, as it just a constructor
            history.init_state(settings.configuration, assets.system_prompt)
        )
    )
    state: State = state_result.value

    ### 6. build the tool registry ###
    tool_registry_result: Result[list[Tool], ToolError] = registry.get_tool_registry()
    if not result.is_ok(tool_registry_result):
        return errors.create_startup_error(
            kind=StartupErrorKind.TOOL_LOAD_FAILURE,
            message=f"Failed to build tool registry: {tool_registry_result.error.message}",
        )
    tool_registry: list[Tool] = tool_registry_result.value

    return Ok((state, client, assets, tool_registry))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

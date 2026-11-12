### ~~~ GLOBAL IMPORTS ~~~ ###
from dotenv import dotenv_values
from openai import OpenAI
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core import (
    result,
    errors,
    StartupError,
    StartupErrorKind,
    Ok,
    Result,
    State,
    Configuration,
    Model,
)
from ..core.state import init_state
from ..core.config import (
    ConnectionSettings,
    Settings,
)
from ..effects.assets import (
    Assets,
    parse_assets_paths,
    load_assets,
)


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
) -> Result[Settings, StartupError]:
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
    """
    ### 1. validate the connection settings ###
    if not (base_url := settings.get("LLM_BASE_URL")):
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="Missing LLM_BASE_URL in settings",
        )
    if not (api_key := settings.get("LLM_API_KEY")):
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message="Missing LLM_API_KEY in settings",
        )
    connection_settings = ConnectionSettings(base_url=base_url, api_key=api_key)

    ### 2. validate the assets paths ###
    assets_paths = parse_assets_paths(settings)

    ### 3. validate the configuration ###
    model_name = settings.get("MODEL_NAME", "gpt-5.6-luna")
    try:
        model = Model(model_name)
    except ValueError:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Invalid MODEL_NAME: {model_name}",
        )
    temperature = float(settings.get("TEMPERATURE", 0.0))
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


def bootstrap() -> Result[tuple[State, OpenAI, Assets], StartupError]:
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
    raw_settings: dict = read_settings()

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
            init_state(settings.configuration, assets.system_prompt)
        )
    )
    if not result.is_ok(state_result):
        return state_result
    state: State = state_result.value

    return Ok((state, client, assets))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

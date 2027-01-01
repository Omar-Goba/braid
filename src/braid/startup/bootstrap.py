### ~~~ GLOBAL IMPORTS ~~~ ###
from dotenv import dotenv_values
from openai import OpenAI
from pathlib import Path
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import PathResolver, ToolError, registry, paths, Tool
from .model import ConnectionSettings, Resources, Settings, Assets, RawSettings
from .errors import StartupErrorKind, StartupError
from braid.conversation import state as history
from braid.fp import result, Result, Ok
from . import assets, config, errors


### ~~~ FUNCTION DEFINITION ~~~ ###
def read_settings() -> Result[RawSettings, StartupError]:
    """
    Reads settings from a .env file and environment variables.
    Args:
        None
    Returns:
        Result[dict, StartupError]: The combined settings or a read error.
    """
    home_dir = Path.home()
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    dotenv_path = config.resolve_config_path(home_dir, xdg_config_home)
    try:
        file_settings = dotenv_values(dotenv_path)
        return Ok({**file_settings, **os.environ})
    except (OSError, ValueError, UnicodeError) as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Unable to read settings: {e}",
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


def bootstrap() -> Result[Resources, StartupError | ToolError]:
    """
    Loads settings and assets, creates the client and initializes the conversation
    and tool registry.

    Returns:
        The assembled resources in an Ok, or the first startup failure in an Err.
    """
    ### 1. Read settings ###
    raw_settings_result = read_settings()
    if not result.is_ok(raw_settings_result):
        return raw_settings_result
    raw_settings = raw_settings_result.value

    ### 2. parse the settings ###
    settings_result: Result[Settings, StartupError] = config.parse_settings(
        raw_settings
    )
    if not result.is_ok(settings_result):
        return settings_result
    settings: Settings = settings_result.value

    ### 3. load the assets ###
    assets_result: Result[Assets, StartupError] = assets.load_assets(
        settings.assets_paths
    )
    if not result.is_ok(assets_result):
        return assets_result
    loaded_assets: Assets = assets_result.value

    ### 4. create the client ###
    client_result: Result[OpenAI, StartupError] = create_client(settings.connection)
    if not result.is_ok(client_result):
        return client_result
    client: OpenAI = client_result.value

    ### 5. initialize the state ###
    state = history.init_state(settings.configuration, loaded_assets.system_prompt)

    ### 6. build the tool registry ###
    tool_registry_result = registry.get_tool_registry()
    if not result.is_ok(tool_registry_result):
        return tool_registry_result
    tool_registry: list[Tool] = tool_registry_result.value

    ### 7. capture the current working directory resolver ###
    path_resolver_result: Result[paths.PathResolver, ToolError] = (
        paths.capture_cwd_resolver()
    )
    if not result.is_ok(path_resolver_result):
        return path_resolver_result
    path_resolver: PathResolver = path_resolver_result.value

    return Ok(
        Resources(
            state=state,
            client=client,
            assets=loaded_assets,
            tools=tool_registry,
            permission_matrix=settings.permission_matrix,
            path_resolver=path_resolver,
        )
    )

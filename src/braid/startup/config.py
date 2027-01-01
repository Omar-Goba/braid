### ~~~ GLOBAL IMPORTS ~~~ ###
from pathlib import Path
import math

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import (
    AssetSource,
    BundledAsset,
    ConnectionSettings,
    AssetSources,
    ExternalAsset,
    RawSettings,
    Settings,
)
from .errors import create_startup_error, StartupErrorKind, StartupError
from braid.permissions import PermissionMatrix, Permission
from braid.conversation import GenerationConfig, Model
from braid.fp import result, Result, Ok
from . import errors

### ~~~ STATE MANAGEMENT ~~~ ###
ASSETS_PATHS_SPECIFICATIONS = {
    "banner": ("BANNER_PATH", "banner.txt"),
    "user_marker": ("USER_MARKER_PATH", "user-marker.txt"),
    "assistant_marker": (
        "ASSISTANT_MARKER_PATH",
        "assistant-marker.txt",
    ),
    "system_prompt": ("SYSTEM_PROMPT_PATH", "system-prompt.md"),
    "throbber": ("THROBBER_PATH", "throbber.json"),
}


### ~~~ FUNCTION DEFINITION ~~~ ###
def parse_asset_source(
    settings: RawSettings, key: str, default: str
) -> Result[AssetSource, StartupError]:
    """
    Parses an asset source from the settings dictionary. If the key is not present in
    the settings, it uses the default value. If the value is absent or blank, it returns
    an error.
    Args:
        settings (dict): A dictionary containing the settings.
        key (str): The key to look for in the settings.
        default (str): The default value to use if the key is not present.
    Returns:
        Result[AssetSource, StartupError]: The parsed path or an error.
    """
    ### check if the key exists in the settings ###
    if key not in settings:
        return Ok(BundledAsset(name=default))

    ### get the value from settings ###
    value = settings[key]

    ### check if the value is absent or is blank ###
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Invalid path for {key}.",
        )

    ### return the Path object ###
    return Ok(ExternalAsset(path=Path(value.strip())))


def parse_asset_sources(settings: RawSettings) -> Result[AssetSources, StartupError]:
    """
    Parses the asset paths from the settings dictionary and returns an AssetsPaths
    object. It uses the ASSETS_PATHS_SPECIFICATIONS to determine the keys and default
    values for each asset path. If a key is not present in the settings, it uses the
    default value. If a value is absent or blank, it returns an error.
    Args:
        settings (dict): A dictionary containing the settings.
    Returns:
        Result[AssetsPaths, StartupError]: The parsed paths or an error.
    """
    ### define the specifications for the assets paths ###
    paths: dict[str, AssetSource] = {}
    for key, (env_var, default_path) in ASSETS_PATHS_SPECIFICATIONS.items():
        path_result = parse_asset_source(settings, env_var, default_path)
        if not result.is_ok(path_result):
            return path_result
        paths[key] = path_result.value

    ### return the AssetsPaths object ###
    return Ok(AssetSources(**paths))


def parse_permission_matrix(
    settings: RawSettings,
) -> Result[PermissionMatrix, StartupError]:
    """
    Parses the permission matrix from the settings dictionary and returns a
    PermissionMatrix object. It looks for keys that start with "BRAID_PERMISSION_" and
    considers the rest of the key as the permission name. The value should be one of
    "allow", "deny", or "ask". If a value is absent or invalid, it returns an error.
    Args:
        settings (dict): A dictionary containing the settings.
    Returns:
        Result[PermissionMatrix, StartupError]: The parsed permission matrix or an
        error.
    """
    key_prefix = "BRAID_PERMISSION_"

    def _parse_permission(
        entry: tuple[str, str | None],
    ) -> Result[tuple[str, Permission], StartupError]:
        """"""
        key, value = entry
        if value is None:
            return create_startup_error(
                kind=StartupErrorKind.INVALID_SETTINGS,
                message="Permission value cannot be None.",
            )
        parsed_value = Permission(value.strip().lower())
        if parsed_value.strip() not in ["allow", "deny", "ask"]:
            return create_startup_error(
                kind=StartupErrorKind.INVALID_SETTINGS,
                message=f"Invalid permission value for {key}: {value}. Must be 'allow', 'deny', or 'ask'.",
            )
        return Ok((key, parsed_value))

    raw_permission = {
        k.removeprefix(key_prefix).lower(): v
        for k, v in settings.items()
        if k.startswith(key_prefix)
    }

    return result.map(
        result.traverse(
            list(raw_permission.items()),
            _parse_permission,
        ),
        dict,
    )


def parse_settings(
    settings: RawSettings,
) -> Result[Settings, StartupError]:
    """
    Parses the settings dictionary and returns structured configuration objects. This
    function just parses the settings and does not perform any I/O operations.
    It does not check whether asset files exist. It does the following:
    1. Validates the connection settings.
    2. Validates the assets paths.
    3. Validates the configuration.
    4. Validates the permission matrix.
    Args:
        settings (dict): A dictionary containing the settings to be parsed.
    Returns:
        Result[Settings, StartupError]: The parsed connection settings, asset paths,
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
    assets_paths_result = parse_asset_sources(settings)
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
        raw_temperature = settings.get("TEMPERATURE", "0.0")
        if raw_temperature is None:
            raise ValueError("TEMPERATURE cannot be None.")
        temperature = float(raw_temperature)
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
    configuration = GenerationConfig(model=model, temperature=temperature)

    ### 4. validate the permission matrix ###
    permission_matrix_result = parse_permission_matrix(settings)
    if not result.is_ok(permission_matrix_result):
        return permission_matrix_result
    permission_matrix = permission_matrix_result.value

    return Ok(
        Settings(
            connection=connection_settings,
            assets_paths=assets_paths,
            configuration=configuration,
            permission_matrix=permission_matrix,
        )
    )

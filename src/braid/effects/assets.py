### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from pathlib import Path

### ~~~ LOCAL IMPORTS ~~~ ###
from ..core.config import AssetsPaths
from ..core import result, Result, Ok, StartupErrorKind, StartupError, errors

### ~~~ STATE MANAGEMENT ~~~ ###
ASSETS_PATHS_SPECIFICATIONS = {
    "banner_path": ("BANNER_PATH", "./axl/banner.txt"),
    "user_marker_path": ("USER_MARKER_PATH", "./axl/user-marker.txt"),
    "assistant_marker_path": (
        "ASSISTANT_MARKER_PATH",
        "./axl/assistant-marker.txt",
    ),
    "system_prompt_path": ("SYSTEM_PROMPT_PATH", "./axl/system-prompt.md"),
}


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class TerminalAssets:
    banner: str
    user_marker: str
    assistant_marker: str


@dataclass(frozen=True, slots=True)
class Assets:
    system_prompt: str
    terminal_assets: TerminalAssets


### ~~~ FUNCTION DEFINITION ~~~ ###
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


def parse_assets_paths(settings: dict) -> AssetsPaths:
    """
    Parses the asset paths from the settings dictionary and returns an AssetsPaths
    object. It uses the ASSETS_PATHS_SPECIFICATIONS to determine the keys and default
    values for each asset path. If a key is not present in the settings, it uses the
    default value. If a value is absent or blank, it raises a ValueError.
    Args:
        settings (dict): A dictionary containing the settings.
    Returns:
        AssetsPaths: An object containing the parsed asset paths.
    Raises:
        ValueError: If any asset path value is absent or blank.
    """
    ### define the specifications for the assets paths ###
    transformed_assets_paths_specifications = {
        key: parse_path(settings, env_var, default_path)
        for key, (env_var, default_path) in ASSETS_PATHS_SPECIFICATIONS.items()
    }

    ### return the AssetsPaths object ###
    return AssetsPaths(**transformed_assets_paths_specifications)


def load_asset(asset_path: Path) -> Result[str, StartupError]:
    """
    Loads the content of an asset file.
    Args:
        asset_path (Path): The path to the asset file.
    Returns:
        str: The content of the asset file.
    """
    if not asset_path.exists():
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Asset file not found: {asset_path}",
        )
    try:
        with open(asset_path, "r", encoding="utf-8") as f:
            return Ok(f.read())
    except IOError as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Error reading asset file {asset_path}: {e}",
        )


def load_assets(assets_paths: AssetsPaths) -> Result[Assets, StartupError]:
    """
    Loads all the assets from the specified paths and returns an Assets object.
    Args:
        assets_paths (AssetsPaths): An object containing the paths to the asset files.
    Returns:
        Assets: An object containing the loaded assets.
    """
    ### load the terminal assets and the system prompt ###
    all_assets_result = result.traverse(
        [
            assets_paths.banner_path,
            assets_paths.user_marker_path,
            assets_paths.assistant_marker_path,
            assets_paths.system_prompt_path,
        ],
        load_asset,
    )
    if not result.is_ok(all_assets_result):
        return all_assets_result
    banner, user_marker, assistant_marker, system_prompt = all_assets_result.value
    terminal_assets = TerminalAssets(
        banner=banner,
        user_marker=user_marker,
        assistant_marker=assistant_marker,
    )
    ### return the Assets object ###
    return Ok(Assets(system_prompt=system_prompt, terminal_assets=terminal_assets))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

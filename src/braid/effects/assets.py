### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
import dataclasses
from pathlib import Path

### ~~~ LOCAL IMPORTS ~~~ ###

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
class AssetsPaths:
    banner_path: Path
    user_marker_path: Path
    assistant_marker_path: Path
    system_prompt_path: Path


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


def load_asset(asset_path: Path) -> str:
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


def load_assets(assets_paths: AssetsPaths) -> Assets:
    """
    Loads all the assets from the specified paths and returns an Assets object.
    Args:
        assets_paths (AssetsPaths): An object containing the paths to the asset files.
    Returns:
        Assets: An object containing the loaded assets.
    Raises:
        FileNotFoundError: If any asset file does not exist.
        IOError: If there is an error reading any asset file.
    """
    ### load the terminal assets ###
    terminal_assets = TerminalAssets(
        banner=load_asset(assets_paths.banner_path),
        user_marker=load_asset(assets_paths.user_marker_path),
        assistant_marker=load_asset(assets_paths.assistant_marker_path),
    )

    ### load the system prompt ###
    system_prompt = load_asset(assets_paths.system_prompt_path)

    ### construct and return the Assets object ###
    return Assets(
        system_prompt=system_prompt,
        terminal_assets=terminal_assets,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

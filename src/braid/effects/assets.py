### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from pathlib import Path
import json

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
    "throbber_path": ("THROBBER_PATH", "./axl/throbber.json"),
}


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Throbber:
    frames: tuple[str, ...]
    interval: int


@dataclass(frozen=True, slots=True)
class TerminalAssets:
    banner: str
    user_marker: str
    assistant_marker: str
    throbber: Throbber


@dataclass(frozen=True, slots=True)
class Assets:
    system_prompt: str
    terminal_assets: TerminalAssets


### ~~~ FUNCTION DEFINITION ~~~ ###
def parse_path(settings: dict, key: str, default: str) -> Result[Path, StartupError]:
    """
    Parses a path from the settings dictionary. If the key is not present, it uses the
    default value. If the value is absent or blank, it returns an error.
    Args:
        settings (dict): A dictionary containing the settings.
        key (str): The key to look for in the settings.
        default (str): The default value to use if the key is not present.
    Returns:
        Result[Path, StartupError]: The parsed path or an invalid-settings error.
    """
    ### check if the key exists in the settings ###
    if key not in settings:
        return Ok(Path(default))

    ### get the value from settings ###
    value = settings[key]

    ### check if the value is absent or is blank ###
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        return errors.create_startup_error(
            kind=StartupErrorKind.INVALID_SETTINGS,
            message=f"Invalid path for {key}.",
        )

    ### return the Path object ###
    return Ok(Path(value))


def parse_assets_paths(settings: dict) -> Result[AssetsPaths, StartupError]:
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
    paths: dict[str, Path] = {}
    for key, (env_var, default_path) in ASSETS_PATHS_SPECIFICATIONS.items():
        path_result = parse_path(settings, env_var, default_path)
        if not result.is_ok(path_result):
            return path_result
        paths[key] = path_result.value

    ### return the AssetsPaths object ###
    return Ok(AssetsPaths(**paths))


def load_asset(asset_path: Path) -> Result[str, StartupError]:
    """
    Loads the content of an asset file.
    Args:
        asset_path (Path): The path to the asset file.
    Returns:
        Result[str, StartupError]: The content of the asset file or an error.
    """
    try:
        with open(asset_path, "r", encoding="utf-8") as f:
            return Ok(f.read())
    except FileNotFoundError:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Asset file not found: {asset_path}",
        )
    except (OSError, ValueError, UnicodeError) as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Error reading asset file {asset_path}: {e}",
        )


def parse_throbber(text: str) -> Result[Throbber, StartupError]:
    """
    Parses and validates the throbber asset.
    Args:
        text (str): JSON containing animation frames and interval in milliseconds.
    Returns:
        Result[Throbber, StartupError]: The parsed throbber or an asset-load error.
    """
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Invalid throbber JSON: {e}",
        )

    if not isinstance(data, dict):
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message="Throbber must be a JSON object with frames and interval.",
        )
    frames = data.get("frames")
    interval = data.get("interval")
    if (
        not isinstance(frames, list)
        or not frames
        or any(not isinstance(frame, str) or not frame.strip() or not frame.isprintable() for frame in frames)
        or type(interval) is not int
        or not 0 < interval <= 60000
    ):
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message="Throbber requires nonempty printable frames and an interval from 1 to 60000 milliseconds.",
        )
    return Ok(Throbber(frames=tuple(frames), interval=interval))


def load_assets(assets_paths: AssetsPaths) -> Result[Assets, StartupError]:
    """
    Loads all the assets from the specified paths and returns an Assets object.
    Args:
        assets_paths (AssetsPaths): An object containing the paths to the asset files.
    Returns:
        Result[Assets, StartupError]: The loaded assets or an asset-load error.
    """
    ### load the terminal assets and the system prompt ###
    all_assets_result = result.traverse(
        [
            assets_paths.banner_path,
            assets_paths.user_marker_path,
            assets_paths.assistant_marker_path,
            assets_paths.system_prompt_path,
            assets_paths.throbber_path,
        ],
        load_asset,
    )
    if not result.is_ok(all_assets_result):
        return all_assets_result
    banner, user_marker, assistant_marker, system_prompt, throbber_text = all_assets_result.value
    throbber_result = parse_throbber(throbber_text)
    if not result.is_ok(throbber_result):
        return throbber_result
    terminal_assets = TerminalAssets(
        banner=banner,
        user_marker=user_marker,
        assistant_marker=assistant_marker,
        throbber=throbber_result.value,
    )
    ### return the Assets object ###
    return Ok(Assets(system_prompt=system_prompt, terminal_assets=terminal_assets))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

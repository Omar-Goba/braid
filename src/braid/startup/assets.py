### ~~~ GLOBAL IMPORTS ~~~ ###
from pathlib import Path
import json

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.terminal import Throbber, TerminalAssets
from .errors import StartupError, StartupErrorKind
from braid.fp import Result, Ok, result
from .model import Assets, AssetsPaths
from . import errors


### ~~~ FUNCTIONS ~~~ ###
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
    banner, user_marker, assistant_marker, system_prompt, throbber_text = (
        all_assets_result.value
    )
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
        or any(
            not isinstance(frame, str) or not frame.strip() or not frame.isprintable()
            for frame in frames
        )
        or type(interval) is not int
        or not 0 < interval <= 60000
    ):
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message="Throbber requires nonempty printable frames and an interval from 1 to 60000 milliseconds.",
        )
    return Ok(Throbber(frames=tuple(frames), interval=interval))


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

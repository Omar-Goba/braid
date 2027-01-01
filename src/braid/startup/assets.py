### ~~~ GLOBAL IMPORTS ~~~ ###
from importlib.resources.abc import Traversable
from importlib.resources import files
from pathlib import Path
import json

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import ExternalAsset, AssetSources, BundledAsset, AssetSource, Assets
from braid.terminal import TerminalAssets, Throbber
from .errors import StartupErrorKind, StartupError
from braid.fp import Result, result, Ok
from . import errors


### ~~~ FUNCTIONS ~~~ ###
def load_asset(source: AssetSource) -> Result[str, StartupError]:
    """
    Loads the asset from the specified source and returns its content as a string.
    Args:
        source (AssetSource): The source of the asset, either an ExternalAsset or a BundledAsset.
    Returns:
        Result[str, StartupError]: The content of the asset or an asset-load error.
    """
    try:
        selected_resource: Path | Traversable
        match source:
            case ExternalAsset(path=path):
                selected_resource = path
            case BundledAsset(name=name):
                selected_resource = files(anchor="braid").joinpath("axl").joinpath(name)
        return Ok(selected_resource.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Asset file not found: {source}.",
        )
    except (OSError, ValueError, UnicodeError) as e:
        return errors.create_startup_error(
            kind=StartupErrorKind.ASSETS_LOAD_FAILURE,
            message=f"Error reading asset file {source}: {e}",
        )


def load_assets(sources: AssetSources) -> Result[Assets, StartupError]:
    """
    Loads all assets from the specified sources and returns an Assets object containing
    the system prompt and terminal assets.
    Args:
        sources (AssetSources): The sources of the assets to load.
    Returns:
        Result[Assets, StartupError]: The loaded assets or an asset-load error.
    """
    ### load the terminal assets and the system prompt ###
    all_assets_result = result.traverse(
        [
            sources.banner,
            sources.user_marker,
            sources.assistant_marker,
            sources.system_prompt,
            sources.throbber,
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


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

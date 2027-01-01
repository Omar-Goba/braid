### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from openai import OpenAI
from pathlib import Path

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import GenerationConfig, State
from braid.permissions import PermissionMatrix
from braid.tools import PathResolver, Tool
from braid.terminal import TerminalAssets


### ~~~ TYPE DEFINITION ~~~ ###
type RawSettings = dict[str, str | None]


@dataclass(frozen=True, slots=True)
class BundledAsset:
    name: str


@dataclass(frozen=True, slots=True)
class ExternalAsset:
    path: Path


type AssetSource = BundledAsset | ExternalAsset


@dataclass(frozen=True, slots=True)
class AssetSources:
    banner: AssetSource
    user_marker: AssetSource
    assistant_marker: AssetSource
    system_prompt: AssetSource
    throbber: AssetSource


@dataclass(frozen=True, slots=True)
class ConnectionSettings:
    base_url: str
    api_key: str


@dataclass(frozen=True, slots=True)
class Settings:
    connection: ConnectionSettings
    assets_paths: AssetSources
    configuration: GenerationConfig
    permission_matrix: PermissionMatrix


@dataclass(frozen=True, slots=True)
class Assets:
    system_prompt: str
    terminal_assets: TerminalAssets


@dataclass(frozen=True, slots=True)
class Resources:
    """Resources assembled once when the CLI starts.

    Attributes:
        state: Initial conversation with the system prompt.
        client: Configured model client shared across turns.
        assets: Loaded system prompt and terminal presentation assets.
        tools: Registered tools available to the agent.
        permission_matrix: Permission matrix for the agent.
        path_resolver: Function to resolve workspace paths.
    """

    state: State
    client: OpenAI
    assets: Assets
    tools: list[Tool]
    permission_matrix: PermissionMatrix
    path_resolver: PathResolver


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

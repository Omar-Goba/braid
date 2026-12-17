### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from pathlib import Path

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import GenerationConfig
from braid.terminal import TerminalAssets


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class AssetsPaths:
    banner_path: Path
    user_marker_path: Path
    assistant_marker_path: Path
    system_prompt_path: Path
    throbber_path: Path = Path("./axl/throbber.json")


@dataclass(frozen=True, slots=True)
class ConnectionSettings:
    base_url: str
    api_key: str


@dataclass(frozen=True, slots=True)
class Settings:
    connection: ConnectionSettings
    assets_paths: AssetsPaths
    configuration: GenerationConfig


@dataclass(frozen=True, slots=True)
class Assets:
    system_prompt: str
    terminal_assets: TerminalAssets


### ~~~ FUNCTIONS ~~~ ###
# None

if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

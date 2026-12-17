### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


### ~~~ TYPE DEFINITION ~~~ ###
class Model(StrEnum):
    SOL = "gpt-5.6-sol"
    TERRA = "gpt-5.6-terra"
    LUNA = "gpt-5.6-luna"
    OSS = "gpt-oss:20b"


@dataclass(frozen=True, slots=True)
class Configuration:
    model: Model = Model.LUNA
    temperature: float = 0.0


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
    configuration: Configuration


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

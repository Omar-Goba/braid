### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum


### ~~~ TYPE DEFINITION ~~~ ###
class Model(StrEnum):
    SOL = "gpt-5.6-sol"
    TERRA = "gpt-5.6-terra"
    LUNA = "gpt-5.6-luna"


@dataclass(frozen=True, slots=True)
class Configuration:
    model: Model = Model.LUNA
    temperature: float = 0.0


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

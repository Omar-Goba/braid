### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum


### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
class ControlCommand(StrEnum):
    """Control commands for the application."""

    Quit = "quit"
    Help = "help"
    Ignore = "ignore"


@dataclass(frozen=True, slots=True)
class Submit:
    """Submit command for the application."""

    prompt: str


type Command = ControlCommand | Submit


### ~~~ FUNCTIONS ~~~ ###
def parse_command(line: str | None) -> Command:
    """"""
    ### clean up the input line ###
    cleaned_line = line.strip().lower() if line else ""

    ### parse the command ###
    if line is None:
        return ControlCommand.Quit
    elif cleaned_line in ("quit", "exit"):
        return ControlCommand.Quit
    elif cleaned_line in ("help", "?"):
        return ControlCommand.Help
    elif cleaned_line == "":
        return ControlCommand.Ignore
    else:
        return Submit(prompt=line)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

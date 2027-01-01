"""Interpret a line of terminal input as a local command or a user prompt."""
### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from enum import StrEnum


### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
class ControlCommand(StrEnum):
    """Actions the REPL handles without launching a turn.

    Attributes:
        Quit: End the session.
        Help: Show the available commands and scroll keys.
        Ignore: Clear the current status and wait for another line.
    """

    Quit = "quit"
    Help = "help"
    Ignore = "ignore"


@dataclass(frozen=True, slots=True)
class Submit:
    """A request to start a new turn.

    Attributes:
        prompt: Original input, including capitalization and surrounding spaces.
    """

    prompt: str


type Command = ControlCommand | Submit


### ~~~ FUNCTIONS ~~~ ###
def parse_command(line: str | None) -> Command:
    """Recognize local commands without changing submitted prompt text.

    Args:
        line: Submitted line, or None on EOF or interruption.

    Returns:
        Quit for None, "quit" or "exit", Help for "help" or "?", and Ignore
        for blank input. Matching ignores case and surrounding whitespace.
        Any other line becomes a Submit containing the original text.
    """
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

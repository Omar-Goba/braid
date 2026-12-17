### ~~~ GLOBAL IMPORTS ~~~ ###
from datetime import datetime

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def get_current_time() -> str:
    """
    Returns the current time as a string in the format "YYYY-MM-DD HH:MM:SS".
    Args:
        None
    Returns:
        str: The current time as a string.
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

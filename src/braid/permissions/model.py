### ~~~ GLOBAL IMPORTS ~~~ ###
from enum import StrEnum

### ~~~ LOCAL IMPORTS ~~~ ###


### ~~~ TYPE DEFINITION ~~~ ###
class Permission(StrEnum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


type PermissionMatrix = dict[str, Permission]

#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

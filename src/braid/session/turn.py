### ~~~ GLOBAL IMPORTS ~~~ ##
from collections.abc import Callable
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.permissions import ApprovalPoll
from braid.conversation import State
from braid.agent import AgentError
from braid.fp import Result


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class TurnHandle:
    """Operations on one background turn.
    Attributes:
        poll: Wait up to the supplied seconds for the single outcome. Receiving
            the outcome removes it from the queue. A timeout returns None.
        cancel: Request cooperative cancellation of the turn.
        poll_approval: Poll for a pending approval request, if any.
    """

    poll: Callable[[float], Result[State, AgentError] | None]
    cancel: Callable[[], None]
    poll_approval: ApprovalPoll


type TurnLauncher = Callable[[State, str], Result[TurnHandle, AgentError]]

### ~~~ FUNCTIONS ~~~ ###


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

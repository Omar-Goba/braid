### ~~~ GLOBAL IMPORTS ~~~ ###
from queue import Queue

from braid.tools.model import ToolCall

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import ApprovalChannel, ApprovalRequest


### ~~~ FUNCTIONS ~~~ ###
def make_approval_channel() -> ApprovalChannel:
    """"""
    _queue: Queue[ApprovalRequest] = Queue()

    def decide(tool_call: ToolCall) -> bool:
        return False

    def poll_approval() -> ApprovalRequest | None:
        return None

    return ApprovalChannel(decide, poll_approval)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

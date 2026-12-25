### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import Future
from queue import Queue, Empty


### ~~~ LOCAL IMPORTS ~~~ ###
from .model import ApprovalChannel, ApprovalRequest
from braid.tools.model import ToolCall


### ~~~ FUNCTIONS ~~~ ###
def make_approval_channel() -> ApprovalChannel:
    """
    Create an approval channel that allows for synchronous decision-making on tool
    calls. The channel consists of a decision capability and a polling mechanism for
    approval requests.
    Args:
        None
    Returns:
        ApprovalChannel: A product type containing a decision capability and a polling
        function for approval requests.
    """
    _queue: Queue[ApprovalRequest] = Queue()

    def decide(tool_call: ToolCall) -> bool:
        to_be: Future[bool] = Future()
        approval_req = ApprovalRequest(tool_call=tool_call, respond=to_be.set_result)
        _queue.put(approval_req)
        return to_be.result()

    def poll_approval() -> ApprovalRequest | None:
        try:
            return _queue.get_nowait()
        except Empty:
            return None

    return ApprovalChannel(decide, poll_approval)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

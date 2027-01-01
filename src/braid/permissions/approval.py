### ~~~ GLOBAL IMPORTS ~~~ ##
from concurrent.futures import Future
from queue import Queue, Empty
from functools import partial
from threading import Lock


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
    closed: bool = False
    pending: set[Future[bool]] = set()
    lock: Lock = Lock()

    def resolve(future: Future[bool], decision: bool) -> None:
        ## aquire the lock ##
        with lock:  # we use the lock for pending
            ## if the future is NOT pending return job is done ##
            if future not in pending:
                return
            ## otherwise remove it from pending cuz its resolved ##
            pending.remove(future)
        ## finally resolve the actual future ##
        future.set_result(decision)

    def decide(tool_call: ToolCall) -> bool:
        ## create a future ##
        to_be: Future[bool] = Future()
        resolver = partial(resolve, to_be)
        ## aquire the lock ##
        with lock:
            ## check if the channel is closed ##
            if closed:
                return False
            approval_req = ApprovalRequest(tool_call=tool_call, respond=resolver)
            ## add the future to the pending ##
            pending.add(to_be)
            ## add the req to the queue ##
            _queue.put(approval_req)
        return to_be.result()

    def poll_approval() -> ApprovalRequest | None:
        ## aquire the lock ##
        with lock:
            ## check closed ##
            if closed:
                return

            ## see if results are ready or not ##
            try:
                return _queue.get_nowait()
            except Empty:
                return None

    def close_channel() -> None:
        nonlocal closed
        ### aquire the lock ###
        with lock:
            ### close the channel ###
            closed = True

            ## take a snapshot of the pending ##
            copy_pending = pending.copy()

            ## clear the pending ##
            pending.clear()

        ## resolve all 'fake' pendings ##
        for f in copy_pending:
            f.set_result(False)

    return ApprovalChannel(decide, poll_approval, close_channel)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

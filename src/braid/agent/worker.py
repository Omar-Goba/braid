### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from queue import Queue, Empty
from threading import Thread


### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import AgentError, AgentErrorKind, create_agent_error
from .capabilities import AgentInvocation
from braid.conversation import State
from braid.fp import Result, Ok, result
from . import errors


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class WorkerHandle[T, E]:
    poll: Callable[[float], Result[T, E] | None]
    cancel: Callable[[], None]
    is_alive: Callable[[], bool]
    join: Callable[[float], None]


type WorkerLauncher = Callable[
    [
        AgentInvocation,
        Callable[[], None],
    ],
    Result[WorkerHandle[State, AgentError], AgentError],
]


### ~~~ FUNCTIONS ~~~ ###
def _execute_turn(
    agent_invocation: AgentInvocation,
    responses: Queue[Result[State, AgentError]],
) -> None:
    """
    Run the LLM request and send its result to the terminal owner.
    Args:
        agent_invocation (AgentInvocation): A Thunk representing a single prepared agent
        invocation for one single turn.
        responses (Queue): The queue receiving the request outcome.
    Returns:
        None
    Effect:
        Calls the LLM and sends an outcome through the queue.
    """
    try:
        responses.put(agent_invocation())
    except BaseException as e:
        responses.put(
            errors.create_agent_error(
                kind=AgentErrorKind.UNEXPECTED_FAILURE,
                message=f"Unexpected model request failure: {e}",
            )
        )


def poll(
    response: Queue[Result[State, AgentError]],
    timeout: float,
) -> Result[State, AgentError] | None:
    """
    Wait for the worker's response until the timeout expires.
    Args:
        response (Queue[Result[State, AgentError]]): The queue to poll for a result.
        timeout (float): The maximum time to wait for a result, in seconds.
    Returns:
        Result[State, AgentError] | None: The worker's result or None on timeout.
    Effect:
        Removes the result from the queue when one is available.
    """
    try:
        return response.get(timeout=timeout)
    except Empty:
        return None


def start_turn(
    agent_invocation: AgentInvocation,
    request_cancellation: Callable[[], None],
) -> Result[WorkerHandle[State, AgentError], AgentError]:
    """
    Construct a worker thread to handle the request and return a handle to it.
    Args:
        agent (Agent): The agent that will handle the request.
        request_cancellation (Callable[[], None]): A function that cancels the request.
    Returns:
        Result[WorkerHandle[State, AgentError], AgentError]: A handle to the worker
        thread or an error.
    Effect:
        Starts a background thread that performs the request.
    """
    ### construct the polling function ###
    responses: Queue[Result[State, AgentError]] = Queue(maxsize=1)
    _poll = partial(poll, responses)
    try:
        thread = Thread(
            target=_execute_turn,
            args=(agent_invocation, responses),
            daemon=True,
        )
        _is_alive = thread.is_alive
        _join = thread.join
        thread.start()
    except Exception as e:
        return errors.create_agent_error(
            kind=AgentErrorKind.UNEXPECTED_FAILURE,
            message=f"Unable to start model request: {e}",
        )
    return Ok(
        WorkerHandle(
            poll=_poll, cancel=request_cancellation, is_alive=_is_alive, join=_join
        )
    )


def stop_worker(
    handle: WorkerHandle[State, AgentError], timeout: float
) -> Result[None, AgentError]:
    """
    Stop the worker thread and wait for it to terminate.
    Args:
        handle (WorkerHandle[State, AgentError]): The handle to the worker thread.
        timeout (float): The maximum time to wait for the thread to terminate, in seconds.
    Returns:
        Result[None, AgentError]: Ok(None) if the thread terminated successfully,
        or an error if it did not terminate within the timeout.
    """
    ### check if worker thread is still alive ###
    if handle.is_alive():
        handle.cancel()

    ### terminate the worker thread ###
    handle.join(timeout)

    ### check if its actually terminated or not ###
    if handle.is_alive():
        return create_agent_error(
            kind=AgentErrorKind.SHUTDOWN_TIMEOUT,
            message="Error: Worker thread did not terminate within the timeout.",
        )
    return Ok(None)


def with_worker[T, E](
    action: Callable[[WorkerLauncher], Result[T, E]],
    timeout: float,
) -> Result[T, E | AgentError]:
    """
    Run an action with a worker thread that handles the request, ensuring that the
    worker thread is properly cleaned up afterward.
    Args:
        action (Callable[[WorkerLauncher], Result[T, E]]): The action to run with the
            worker thread.
        timeout (float): The maximum time to wait for the worker thread to terminate,
            in seconds.
    Returns:
        Result[T, E | AgentError]: The result of the action or an error if the worker
            thread did not terminate within the timeout.
    """

    def cleanup() -> Result[None, AgentError]:
        return Ok(None)

    def _launch_worker(
        agent_invocation: AgentInvocation,
        request_cancellation: Callable[[], None],
    ) -> Result[WorkerHandle[State, AgentError], AgentError]:
        """"""
        nonlocal cleanup

        handle_result = start_turn(agent_invocation, request_cancellation)

        if result.is_ok(handle_result):
            cleanup = partial(stop_worker, handle_result.value, timeout)

        return handle_result

    try:
        action_result = action(_launch_worker)
    finally:
        cleanup_result = cleanup()

    return result.then(cleanup_result, action_result)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

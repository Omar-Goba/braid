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
    """Operations on one background turn.

    Attributes:
        poll: Wait up to the supplied seconds for the single outcome. Receiving
            the outcome removes it from the queue. A timeout returns None.
        cancel: Request cooperative cancellation of the turn.
        is_alive: Report whether the worker thread is still running.
        join: Wait up to the supplied seconds for the thread to finish.
    """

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
    """Run a prepared turn and publish its outcome to the waiting caller.

    Args:
        agent_invocation: Zero-argument callable for the complete turn,
            including any model requests and tool batches.
        responses: Queue that receives the result or an unexpected failure.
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
    """Start a daemon thread for one prepared agent invocation.

    Args:
        agent_invocation: Zero-argument callable for this turn.
        request_cancellation: Signal the cancellation event observed by the agent.

    Returns:
        A handle for the started worker or an agent error if launch fails.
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
    """Request cancellation of a live worker and wait for it to finish.

    Args:
        handle: Worker to check and join.
        timeout: Maximum number of seconds to wait in the join.

    Returns:
        Ok(None) if the worker has stopped. A SHUTDOWN_TIMEOUT error means
        the thread was still alive after the wait and may continue running.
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
    """Give an action a launcher and attempt cleanup when the action exits.

    The caller must let each turn finish before starting another. Cleanup
    tracks only the most recent successful launch. If the action raises,
    cleanup runs before the exception propagates.

    Args:
        action: Session operation that accepts the launcher.
        timeout: Maximum number of seconds to wait for the last worker at exit.

    Returns:
        The action's result when cleanup succeeds, or the cleanup error if
        the worker is still running after the wait.
    """

    def cleanup() -> Result[None, AgentError]:
        return Ok(None)

    def _launch_worker(
        agent_invocation: AgentInvocation,
        request_cancellation: Callable[[], None],
    ) -> Result[WorkerHandle[State, AgentError], AgentError]:
        """Start a turn and register its cleanup only after a successful launch.

        Args:
            agent_invocation: Prepared agent call for the new turn.
            request_cancellation: Signal cancellation for this turn.

        Returns:
            The new worker handle or a launch error. A failed launch leaves the
            previous cleanup operation in place.
        """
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

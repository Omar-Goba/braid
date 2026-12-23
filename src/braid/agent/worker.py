### ~~~ GLOBAL IMPORTS ~~~ ###
from queue import Queue, Empty
from threading import Thread
from typing import Callable

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import AgentError, AgentErrorKind
from braid.conversation import State
from braid.fp import Result, Ok
from .capabilities import AgentInvocation
from . import errors

### ~~~ TYPE DEFINITION ~~~ ###
# None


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


def start_turn(
    agent_invocation: AgentInvocation,
) -> Result[Queue[Result[State, AgentError]], AgentError]:
    """
    Starts a background thread that performs the request to the LLM and returns a queue
    that will receive the result of the request.
    Args:
        state (State): The current state of the conversation.
        prompt (str): The user's prompt.
        agent (Agent): The agent that will handle the request.
    Returns:
        Result[Queue[Result[State, AgentError]], AgentError]: A queue for the request
        result, or an error if the worker could not start.
    Effect:
        Starts a background thread that performs the request.
    """
    responses: Queue[Result[State, AgentError]] = Queue(maxsize=1)
    try:
        Thread(
            target=_execute_turn,
            args=(agent_invocation, responses),
            daemon=True,
        ).start()
    except Exception as e:
        return errors.create_agent_error(
            kind=AgentErrorKind.UNEXPECTED_FAILURE,
            message=f"Unable to start model request: {e}",
        )
    return Ok(responses)


def poll(
    response: Queue[Result[State, AgentError]],
    timeout: float,
    request_cancellation: Callable[[], None],
) -> Result[State, AgentError] | None:
    """
    Polls the response queue for a result, waiting up to the specified timeout. If the
    timeout is reached, returns None. If a KeyboardInterrupt is received, it calls the
    provided cancellation function and returns None.
    Args:
        response (Queue[Result[State, AgentError]]): The queue to poll for a result.
        timeout (int): The maximum time to wait for a result, in seconds.
        request_cancellation (Callable[[], None]): A function to call if a
        KeyboardInterrupt is received, to request cancellation of the ongoing operation.
    Returns:
        Result[State, AgentError] | None: The result from the queue, or None if the
        timeout was reached.
    """
    try:
        return response.get(timeout=timeout)
    except Empty:
        return None
    except KeyboardInterrupt:
        request_cancellation()
        return None


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

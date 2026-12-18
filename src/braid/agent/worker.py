### ~~~ GLOBAL IMPORTS ~~~ ###
from threading import Thread
from queue import Queue

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import AgentError, AgentErrorKind
from braid.conversation import State
from braid.fp import Result, Ok
from .capabilities import Agent
from . import errors

### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def _run_turn(
    state: State,
    prompt: str,
    agent: Agent,
    responses: Queue[Result[State, AgentError]],
) -> None:
    """
    Run the LLM request and send its result to the terminal owner.
    Args:
        state (State): The current state of the conversation.
        prompt (str): The user's prompt.
        agent (Agent): The agent that will handle the request.
        responses (Queue): The queue receiving the request outcome.
    Returns:
        None
    Effect:
        Calls the LLM and sends an outcome through the queue.
    """
    try:
        responses.put(agent(state, prompt))
    except BaseException as e:
        responses.put(
            errors.create_agent_error(
                kind=AgentErrorKind.UNEXPECTED_FAILURE,
                message=f"Unexpected model request failure: {e}",
            )
        )


def start_turn(
    state: State, prompt: str, agent: Agent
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
            target=_run_turn,
            args=(state, prompt, agent, responses),
            daemon=True,
        ).start()
    except Exception as e:
        return errors.create_agent_error(
            kind=AgentErrorKind.UNEXPECTED_FAILURE,
            message=f"Unable to start model request: {e}",
        )
    return Ok(responses)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

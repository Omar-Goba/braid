### ~~~ GLOBAL IMPORTS ~~~ ###
from threading import Thread
from openai import OpenAI
from queue import Queue

### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import AgentError, AgentErrorKind
from braid.conversation import State
from braid.fp import Result, Ok
from braid.tools import Tool
from . import errors, loop

### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def _run_request(
    state: State,
    tools: list[Tool],
    client: OpenAI,
    prompt: str,
    responses: Queue[Result[State, AgentError]],
) -> None:
    """
    Run the LLM request and send its result to the terminal owner.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        client (OpenAI): The client used to make the request.
        prompt (str): The user's prompt.
        responses (Queue): The queue receiving the request outcome.
    Returns:
        None
    Effect:
        Calls the LLM and sends an outcome through the queue.
    """
    try:
        responses.put(loop.run_turn(state, tools, client, prompt))
    except BaseException as e:
        responses.put(
            errors.create_agent_error(
                kind=AgentErrorKind.UNEXPECTED_FAILURE,
                message=f"Unexpected model request failure: {e}",
            )
        )


def start_request(
    state: State, tools: list[Tool], client: OpenAI, prompt: str
) -> Result[Queue[Result[State, AgentError]], AgentError]:
    """
    Start an LLM request in the background.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        client (OpenAI): The client used to make the request.
        prompt (str): The user's prompt.
    Returns:
        Result[Queue[Result[State, AgentError]], AgentError]: A queue for the request
        result, or an error if the worker could not start.
    Effect:
        Starts a background thread that performs the request.
    """
    responses: Queue[Result[State, AgentError]] = Queue(maxsize=1)
    try:
        Thread(
            target=_run_request,
            args=(state, tools, client, prompt, responses),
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

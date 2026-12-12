### ~~~ GLOBAL IMPORTS ~~~ ###
from openai.types.responses import Response
from threading import Thread
from openai import OpenAI
from queue import Queue


### ~~~ LOCAL IMPORTS ~~~ ###
from ..core.state import State, get_conversation
from ..core.turn import Reply, prepare_turn, complete_turn
from ..core.errors import ChatError, ChatErrorKind, create_chat_error
from ..core.result import Result, Ok, map
from ..effects.tools import Tool, prepare_tools_for_llm


### ~~~ FUNCTIONS ~~~ ###
def interpret_response(response: Response) -> Result[Reply, ChatError]:
    """
    Interprets the response from the LLM and returns a Result object containing either
    a Reply object or a ChatError object.
    Args:
        response (Response): The response object from the LLM.
    Returns:
        Result[Reply, ChatError]: A Result object containing either a Reply object or
            a ChatError object.
    """
    ### extract all that we need ###
    try:
        response_text: str = response.output_text
        usage = response.usage
        status = response.status
    except (AttributeError, TypeError, ValueError) as e:
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message=f"Invalid response from the model: {e}",
        )

    ### validate the status first ###
    if status != "completed":
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message=f"LLM call failed with status: {status}. Response object: {response}",
        )
    if usage is None:
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message="Usage object is None. Cannot extract token counts.",
        )
    if not isinstance(response_text, str) or response_text.strip() == "":
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message="Response text is empty. Response contains no usable text.",
        )

    ### construct the reply object ###
    try:
        reply = Reply(
            response_text,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
        )
    except AttributeError as e:
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message=f"Invalid usage information: {e}",
        )

    ### construct the result object ###
    return Ok(reply)


def request_reply(
    state: State, tools: list[Tool], client: OpenAI
) -> Result[Reply, ChatError]:
    """
    Requests a reply from the LLM based on the current state of the conversation.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        client (OpenAI): The OpenAI client used to make the request.
    Returns:
        Result[Reply, ChatError]: A Result object containing either a Reply object or
            a ChatError object.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` to have been called before this stage.
        > this is subject to change when we do tool calls
    """
    ### transform the logs to a dict object to be passed ###
    conversation: list[dict] = get_conversation(state)

    ### make the call ###
    try:
        response_object = client.responses.create(
            model=state.config.model,
            input=conversation,  # type: ignore
            tools=prepare_tools_for_llm(tools),  # type: ignore
        )
    except Exception as e:
        return create_chat_error(
            kind=ChatErrorKind.API_REJECTION,
            message=f"LLM call failed with error: {e}",
        )

    ### interpret the response and return the result ###
    result: Result = interpret_response(response_object)

    return result


def call_llm(
    state: State, tools: list[Tool], client: OpenAI, prompt: str
) -> Result[State, ChatError]:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        Result[State, ChatError]: A Result object containing either a new State object
            or a ChatError object.
    """
    ### 1. Prepare the turn (pure) ###
    pending_state = prepare_turn(state, prompt)

    ### 2. Request a reply (impure) ###
    reply_result: Result[Reply, ChatError] = request_reply(pending_state, tools, client)

    ### 3. Complete the turn (pure) ###
    new_state_result = map(
        reply_result, lambda reply: complete_turn(pending_state, reply)
    )

    return new_state_result


def _run_request(
    state: State,
    tools: list[Tool],
    client: OpenAI,
    prompt: str,
    responses: Queue[Result[State, ChatError]],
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
        responses.put(call_llm(state, tools, client, prompt))
    except BaseException as e:
        responses.put(
            create_chat_error(
                kind=ChatErrorKind.UNEXPECTED_FAILURE,
                message=f"Unexpected model request failure: {e}",
            )
        )


def start_request(
    state: State, tools: list[Tool], client: OpenAI, prompt: str
) -> Result[Queue[Result[State, ChatError]], ChatError]:
    """
    Start an LLM request in the background.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        client (OpenAI): The client used to make the request.
        prompt (str): The user's prompt.
    Returns:
        Result[Queue[Result[State, ChatError]], ChatError]: A queue for the request
        result, or an error if the worker could not start.
    Effect:
        Starts a background thread that performs the request.
    """
    responses: Queue[Result[State, ChatError]] = Queue(maxsize=1)
    try:
        Thread(
            target=_run_request,
            args=(state, tools, client, prompt, responses),
            daemon=True,
        ).start()
    except Exception as e:
        return create_chat_error(
            kind=ChatErrorKind.UNEXPECTED_FAILURE,
            message=f"Unable to start model request: {e}",
        )
    return Ok(responses)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

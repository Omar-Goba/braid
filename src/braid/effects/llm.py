### GLOBAL IMPORTS ###
import re
from openai.types.responses import Response
from openai import OpenAI


### LOCAL IMPORTS ###
from ..core.state import State, get_conversation
from ..core.turn import Reply, prepare_turn, complete_turn
from ..core.errors import ChatError, ChatErrorKind
from ..core.result import Result, Ok, Err, map, bind

### STATE MANAGEMENT ###
# None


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
    response_text: str = response.output_text
    usage = response.usage
    status = response.status

    ### validate the status first ###
    if status != "completed":
        return Err(
            ChatError(
                kind=ChatErrorKind.INVALID_RESPONSE,
                message=f"LLM call failed with status: {status}. Response object: {response}",
            )
        )
    if usage is None:
        return Err(
            ChatError(
                kind=ChatErrorKind.INVALID_RESPONSE,
                message="Usage object is None. Cannot extract token counts.",
            )
        )
    if response_text.strip() == "":
        return Err(
            ChatError(
                kind=ChatErrorKind.INVALID_RESPONSE,
                message="Response text is empty. Response contains no usable text.",
            )
        )

    ### construct the reply object ###
    reply = Reply(
        response_text,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )

    ### construct the result object ###
    return Ok(reply)


def request_reply(state: State, client: OpenAI) -> Result[Reply, ChatError]:
    """
    Requests a reply from the LLM based on the current state of the conversation.
    Args:
        state (State): The current state of the conversation.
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
        )
    except Exception as e:
        return Err(
            ChatError(
                kind=ChatErrorKind.API_REJECTION,
                message=f"LLM call failed with error: {e}",
            )
        )

    ### interpret the response and return the result ###
    result: Result = interpret_response(response_object)

    return result


def call_llm(state: State, client: OpenAI, prompt: str) -> Result[State, ChatError]:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        Result[State, ChatError]: A Result object containing either a new State object
            or a ChatError object.
    """
    ### 1. Prepare the turn (pure) ###
    pending_state = prepare_turn(state, prompt)

    ### 2. Request a reply (impure) ###
    reply_result: Result[Reply, ChatError] = request_reply(pending_state, client)

    ### 3. Complete the turn (pure) ###
    new_state_result = map(
        reply_result, lambda reply: complete_turn(pending_state, reply)
    )

    return new_state_result


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

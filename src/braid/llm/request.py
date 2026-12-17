### ~~~ GLOBAL IMPORTS ~~~ ###
from openai import (
    APIResponseValidationError,
    APIConnectionError,
    APITimeoutError,
    APIStatusError,
    OpenAI,
)

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import State, Reply, ConversationEvent
from braid.conversation import state as history
from .errors import LLMError, LLMErrorKind
from braid.tools import Tool, registry
from braid.fp import Result, result
from . import errors, protocol

### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def request_reply(
    state: State, tools: list[Tool], client: OpenAI
) -> Result[Reply, LLMError]:
    """
    Requests a reply from the LLM based on the current state of the conversation.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        client (OpenAI): The OpenAI client used to make the request.
    Returns:
        Result[Reply, LLMError]: A Result object containing either a Reply object or
            an LLMError object.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` to have been called before this stage.
        > this is subject to change when we do tool calls
    """
    ### transform the states to a flat list of events ###
    conversation: list[ConversationEvent] = history.get_events(state)

    ### traverse the conversation and serialise each event ###
    serialised_conversation_result: Result[list[dict], LLMError] = result.traverse(
        conversation, protocol.serialise_event
    )

    ### early return if serialisation failed ###
    if not result.is_ok(serialised_conversation_result):
        return serialised_conversation_result

    ### make the call ###
    try:
        response_object = client.responses.create(
            model=state.config.model,
            input=serialised_conversation_result.value,  # type: ignore
            tools=registry.prepare_tools_for_llm(tools),  # type: ignore
        )
    except APITimeoutError as e:
        return errors.create_llm_error(
            kind=LLMErrorKind.TIMEOUT,
            message=f"LLM request timed out: {e}",
        )
    except APIConnectionError as e:
        return errors.create_llm_error(
            kind=LLMErrorKind.CONNECTION,
            message=f"LLM connection failed: {e}",
        )
    except APIResponseValidationError as e:
        return errors.create_llm_error(
            kind=LLMErrorKind.INVALID_RESPONSE,
            message=f"Invalid model response: {e}",
        )
    except APIStatusError as e:
        return errors.create_llm_error(
            kind=LLMErrorKind.API_REJECTION,
            message=f"LLM call failed with error: {e}",
        )

    ### interpret the response and return the result ###
    return protocol.interpret_response(response_object)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

### ~~~ GLOBAL IMPORTS ~~~ ###
from openai import OpenAI

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core.errors import ChatErrorKind, ChatError, create_chat_error
from braid.conversation import State, Reply, ConversationEvent
from braid.conversation import state as history
from braid.tools import Tool, registry
from braid.fp import Result, result
from . import protocol

### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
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
    ### transform the states to a flat list of events ###
    conversation: list[ConversationEvent] = history.get_events(state)

    ### traverse the conversation and serialise each event ###
    serialised_conversation_result: Result[list[dict], ChatError] = result.traverse(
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
    except Exception as e:
        return create_chat_error(
            kind=ChatErrorKind.API_REJECTION,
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

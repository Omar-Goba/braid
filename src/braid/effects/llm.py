### ~~~ GLOBAL IMPORTS ~~~ ###
from openai.types.responses import Response, ResponseOutputItem
from threading import Thread
from openai import OpenAI
from queue import Queue
import json


### ~~~ LOCAL IMPORTS ~~~ ###
from ..core import (
    Message,
    ToolCall,
    ToolCallResult,
    ConversationEvent,
    State,
    Reply,
    ChatError,
    ChatErrorKind,
    Result,
    Ok,
    Err,
)
from ..effects.tools import Tool, prepare_tools_for_llm, run_tool_call_for_llm
from ..core.turn import prepare_turn, complete_turn
from ..core.errors import create_chat_error
from ..core.state import get_conversation, append_new_state
from ..core.result import traverse, is_ok
from ..core import result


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
        """
        1. get the response output list
        2. get the actual text if any ofc
        3. get the usage and status
        4. go thro the outputs and get the calls if any ofc
        """
        ## get the response output list ##
        response_output: list[ResponseOutputItem] = response.output

        ## get the actual text if any ofc ##
        output_text: str = response.output_text.strip()

        ## get the usage and status ##
        usage = response.usage
        status = response.status

        ## go thro the outputs and get the calls if any ofc ##
        tools: list[ToolCall] = [
            ToolCall(
                call_id=output.call_id,
                name=output.name,
                args=json.loads(output.arguments) if output.arguments else {},
            )
            for output in response_output
            if output.type == "function_call"
        ]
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
    if (
        usage is None
        or not hasattr(usage, "input_tokens")
        or not hasattr(usage, "output_tokens")
    ):
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message="Usage object is None. Cannot extract token counts.",
        )
    if tools == [] and output_text == "":
        return create_chat_error(
            kind=ChatErrorKind.INVALID_RESPONSE,
            message="No output text or tool calls found in the response.",
        )

    ### construct the reply object ###
    reply = Reply(
        text=output_text,
        tools=tools,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )

    ### construct the result object ###
    return Ok(reply)


def serialise_event(event: ConversationEvent) -> Result[dict, ChatError]:
    """
    Serialises a ConversationEvent into a dictionary suitable for sending to the LLM.
    Args:
        event (ConversationEvent): The event to serialise.
    Returns:
        Result[dict, ChatError]: A Result object containing either a dictionary
            representation of the event or a ChatError object.
    """
    ### serialise the event using structural pattern matching ###
    match event:
        ## 1. serialise a message event ##
        case Message(role=role, content=content):
            return Ok({"role": role.value, "content": content})
        ## 2. serialise a tool call event ##
        case ToolCall(call_id=call_id, name=name, args=args):
            try:
                return Ok(
                    {
                        "type": "function_call",
                        "call_id": call_id,
                        "name": name,
                        "arguments": json.dumps(args),
                    }
                )
            except (TypeError, ValueError) as e:
                return create_chat_error(
                    kind=ChatErrorKind.INVALID_RESPONSE,
                    message=f"Failed to serialise tool call arguments: {e}",
                )
        ## 3. serialise a tool call result event with a string result ##
        case ToolCallResult(call_id=call_id, result=Ok(result)) if isinstance(
            result, str
        ):
            return Ok(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": result,
                }
            )
        ## 4. serialise a tool call result event with a non-string result ##
        case ToolCallResult(call_id=call_id, result=Ok(result)):
            try:
                return Ok(
                    {
                        "type": "function_call_output",
                        "call_id": call_id,
                        "output": json.dumps(result),
                    }
                )
            except (TypeError, ValueError) as e:
                return create_chat_error(
                    kind=ChatErrorKind.INVALID_RESPONSE,
                    message=f"Failed to serialise tool call result: {e}",
                )
        ## 5. serialise a tool call result event with an error ##
        case ToolCallResult(call_id=call_id, result=Err(error)):
            return Ok(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": f"Error({error.kind.value}): {error.message}",
                }
            )
        ## 6. handle unknown event types ##
        case _:
            return create_chat_error(
                kind=ChatErrorKind.INVALID_RESPONSE,
                message=f"Unknown event type: {event}",
            )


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
    conversation: list[ConversationEvent] = get_conversation(state)

    ### traverse the conversation and serialise each event ###
    serialised_conversation_result: Result[list[dict], ChatError] = traverse(
        conversation, serialise_event
    )

    ### early return if serialisation failed ###
    if not is_ok(serialised_conversation_result):
        return serialised_conversation_result

    ### make the call ###
    try:
        response_object = client.responses.create(
            model=state.config.model,
            input=serialised_conversation_result.value,  # type: ignore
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


def process_reply(
    state: State,
    tools: list[Tool],
    reply: Reply,
) -> State:
    """
    Processes the reply from the LLM and updates the conversation state accordingly.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        reply (Reply): The reply from the LLM containing text, tool calls, and token
            usage information.
    Returns:
        State: The updated state of the conversation after processing the reply.
    """
    ### 1. complete the turn (pure) ###
    new_state = complete_turn(state, reply)

    ### 2. handle tool calls (impure) ###
    tool_call_responses: list[ToolCallResult] = [
        run_tool_call_for_llm(tool_call, tools) for tool_call in reply.tools
    ]

    ### 3. append the new state to the conversation (pure) ###
    new_state = append_new_state(
        state=new_state,
        events=tool_call_responses,
    )

    return new_state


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

    ### 3. process the reply (impure) ###
    new_state_result = result.map(
        reply_result,
        lambda r: process_reply(pending_state, tools, r),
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

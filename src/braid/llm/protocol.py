### ~~~ GLOBAL IMPORTS ~~~ ###
from openai.types.responses import Response, ResponseOutputItem
import json

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import ConversationEvent, Message, Reply
from braid.tools import ToolCall, ToolCallResult
from .errors import LLMError, LLMErrorKind
from braid.fp import Result, Ok, Err
from . import errors


### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def interpret_response(response: Response) -> Result[Reply, LLMError]:
    """
    Interprets the response from the LLM and returns a Result object containing either
    a Reply object or an LLMError object.
    Args:
        response (Response): The response object from the LLM.
    Returns:
        Result[Reply, LLMError]: A Result object containing either a Reply object or
            an LLMError object.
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
        return errors.create_llm_error(
            kind=LLMErrorKind.INVALID_RESPONSE,
            message=f"Invalid response from the model: {e}",
        )

    ### validate the status first ###
    if status != "completed":
        return errors.create_llm_error(
            kind=LLMErrorKind.INVALID_RESPONSE,
            message=f"LLM call failed with status: {status}. Response object: {response}",
        )
    if (
        usage is None
        or not hasattr(usage, "input_tokens")
        or not hasattr(usage, "output_tokens")
    ):
        return errors.create_llm_error(
            kind=LLMErrorKind.INVALID_RESPONSE,
            message="Usage object is None. Cannot extract token counts.",
        )
    if tools == [] and output_text == "":
        return errors.create_llm_error(
            kind=LLMErrorKind.INVALID_RESPONSE,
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


def serialise_event(event: ConversationEvent) -> Result[dict, LLMError]:
    """
    Serialises a ConversationEvent into a dictionary suitable for sending to the LLM.
    Args:
        event (ConversationEvent): The event to serialise.
    Returns:
        Result[dict, LLMError]: A Result object containing either a dictionary
            representation of the event or an LLMError object.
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
                return errors.create_llm_error(
                    kind=LLMErrorKind.INVALID_RESPONSE,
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
                return errors.create_llm_error(
                    kind=LLMErrorKind.INVALID_RESPONSE,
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
            return errors.create_llm_error(
                kind=LLMErrorKind.INVALID_RESPONSE,
                message=f"Unknown event type: {event}",
            )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

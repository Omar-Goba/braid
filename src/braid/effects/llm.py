## ~~~ GLOBAL IMPORTS ~~~ ###
from threading import Thread
from openai import OpenAI
from queue import Queue


### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core.errors import ChatError, ChatErrorKind, create_chat_error
from braid.fp import result, trampoline, Result, Ok, Step, Done, Bounce
from braid.tools import Tool, ToolCallResult, registry, execution
from braid.conversation import State, Reply, ConversationEvent
from braid.conversation import state as history, transitions
from braid.llm import protocol, request

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_TOOL_ITER = 5


### ~~~ FUNCTIONS ~~~ ###


def process_reply(
    state: State,
    tools: list[Tool],
    reply: Reply,
) -> State:
    """
    Processes the reply from the LLM and updates the conversation state accordingly.
    This function if completed creates two new states, one for the LLM response and one
    for the tool call results.
    Args:
        state (State): The current state of the conversation.
        tools (list[Tool]): The list of available tools for the LLM.
        reply (Reply): The reply from the LLM containing text, tool calls, and token
            usage information.
    Returns:
        State: The updated state of the conversation after processing the reply.
    """
    ### 1. complete the turn (pure) ###
    new_state = transitions.complete_turn(state, reply)

    ### 2. handle tool calls (impure) ###
    tool_call_responses: list[ToolCallResult] = [
        execution.run_tool_call_for_llm(tool_call, tools) for tool_call in reply.tools
    ]

    ### 3. append the new state to the conversation (pure) ###
    new_state = history.append_new_state(
        state=new_state,
        events=tool_call_responses,
    )

    return new_state


def run_turn(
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
    Note:
        This function depends on a global constant MAX_TOOL_ITER to limit the number of
        tool iterations. TODO: this needs to be migrated to the config.
    """
    ### 1. Prepare the turn (pure) ###
    pending_state: State = transitions.prepare_turn(state, prompt)

    def _turn(current_state: State, remaining: int) -> Step[Result[State, ChatError]]:
        """
        Recursive function to handle the turn-taking process with the LLM.
        Args:
            current_state (State): The current state of the conversation.
        Returns:
            Step[Result[State, ChatError]]: A Step object containing either a new State
                object or a ChatError object.
        """
        ### 2.0. base case check [max tool iterations] (pure) ###
        if remaining <= 0:
            return Done(
                create_chat_error(
                    kind=ChatErrorKind.MAX_TOOL_ITERATIONS,
                    message=f"Maximum tool iterations ({MAX_TOOL_ITER}) reached.",
                )
            )
        ### 2.1. make the request to the LLM (impure) ###
        reply_result = request.request_reply(current_state, tools, client)

        ### 2.2. base case check [error on reply] (pure) ###
        if not result.is_ok(reply_result):
            return Done(reply_result)
        reply = reply_result.value

        ### 2.3. process the reply (impure) ###
        new_state = process_reply(current_state, tools, reply)

        ### 2.4. base case check [no tool calls] (pure) ###
        if len(reply.tools) == 0:
            return Done(Ok(new_state))

        ### 2.5. recursive case (pure) ###
        return Bounce(lambda: _turn(new_state, remaining - 1))

    return trampoline.run(_turn(pending_state, MAX_TOOL_ITER))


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
        responses.put(run_turn(state, tools, client, prompt))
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

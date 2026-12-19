### ~~~ GLOBAL IMPORTS ~~~ ###
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import State, Reply, transitions, state as history
from braid.fp import Result, Step, Done, result, trampoline, Ok, Bounce
from braid.tools import ToolCallResult
from .errors import AgentError, AgentErrorKind
from .capabilities import ToolsCapability, SessionCapabilities, Agent, TurnCapabilities
from . import errors

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_TOOL_ITER = 5


### ~~~ FUNCTIONS ~~~ ###
def process_reply(
    state: State,
    execute_tools: ToolsCapability,
    reply: Reply,
) -> State:
    """
    Processes the reply from the LLM and updates the conversation state accordingly.
    This function if completed creates two new states, one for the LLM response and one
    for the tool call results.
    Args:
        state (State): The current state of the conversation.
        execute_tools (ToolsCapability): The capability to execute tool calls.
        reply (Reply): The reply from the LLM containing text, tool calls, and token
            usage information.
    Returns:
        State: The updated state of the conversation after processing the reply.
    """
    ### 1. complete the turn (pure) ###
    new_state = transitions.complete_turn(state, reply)

    ### 2. handle tool calls (impure) ###
    tool_call_responses: tuple[ToolCallResult, ...] = execute_tools(reply.tools)

    ### 3. append the new state to the conversation (pure) ###
    new_state = history.append_new_state(
        state=new_state,
        events=tool_call_responses,
    )

    return new_state


def run_turn(
    session_capabilities: SessionCapabilities,
    turn_capabilities: TurnCapabilities,
    state: State,
    prompt: str,
) -> Result[State, AgentError]:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        session_capabilities (SessionCapabilities): The capabilities for the current
            session, including the ability to request replies from the LLM and execute
            tool calls.
        turn_capabilities (TurnCapabilities): The capabilities for the current turn,
            including the ability to check for cancellation.
        state (State): The current state of the conversation.
        prompt (str): The prompt to send to the LLM.
    Returns:
        Result[State, AgentError]: A Result object containing either a new State object
            or an AgentError object.
    Note:
        This function depends on a global constant MAX_TOOL_ITER to limit the number of
        tool iterations. TODO: this needs to be migrated to the config.
    """
    ### 1. Prepare the turn (pure) ###
    pending_state: State = transitions.prepare_turn(state, prompt)

    def _turn(current_state: State, remaining: int) -> Step[Result[State, AgentError]]:
        """
        Recursive function to handle the turn-taking process with the LLM.
        Args:
            current_state (State): The current state of the conversation.
        Returns:
            Step[Result[State, AgentError]]: A Step object containing either a new State
                object or an AgentError object.
        """
        ### base case check [turn cancelled] before llm request (impure) ###
        if turn_capabilities.is_cancelled():
            return Done(
                errors.create_agent_error(
                    AgentErrorKind.CANCELLATION,
                    "Turn cancelled by user.",
                )
            )

        ### base case check [max tool iterations] (pure) ###
        if remaining <= 0:
            return Done(
                errors.create_agent_error(
                    AgentErrorKind.MAX_TOOL_ITERATIONS,
                    f"Maximum tool iterations ({MAX_TOOL_ITER}) reached.",
                )
            )

        ### make the request to the LLM (impure) ###
        reply_result = session_capabilities.request_reply(current_state)

        ### base case check [turn cancelled] before tool execution (impure) ###
        if turn_capabilities.is_cancelled():
            return Done(
                errors.create_agent_error(
                    AgentErrorKind.CANCELLATION,
                    "Turn cancelled by user.",
                )
            )

        ### base case check [error on reply] (pure) ###
        if not result.is_ok(reply_result):
            cause = reply_result.error
            return Done(
                errors.create_agent_error(
                    kind=AgentErrorKind.LLM_FAILURE,
                    message=cause.message,
                    cause=cause,
                )
            )
        reply = reply_result.value

        ### 2.2. process the reply (impure) ###
        new_state = process_reply(
            current_state, session_capabilities.execute_tools, reply
        )

        ### 2.2. base case check [no tool calls] (pure) ###
        if len(reply.tools) == 0:
            return Done(Ok(new_state))

        ### 2.5. recursive case (pure) ###
        return Bounce(lambda: _turn(new_state, remaining - 1))

    return trampoline.run(_turn(pending_state, MAX_TOOL_ITER))


def make_agent(session_capabilities: SessionCapabilities) -> Agent:
    """
    Creates an agent function that can be used to run a turn of conversation with the
    LLM.
    Args:
        session_capabilities (SessionCapabilities): The capabilities for the current
            session, including the ability to request replies from the LLM and execute
            tool calls.
    Returns:
        Agent: A function that takes a State and a prompt string, and returns a Result
            containing either a new State or an AgentError.
    """
    return partial(run_turn, session_capabilities)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

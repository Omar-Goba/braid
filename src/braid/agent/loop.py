### ~~~ GLOBAL IMPORTS ~~~ ###
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import State, Reply, transitions, state as history
from braid.fp import Result, Step, Done, result, trampoline, Ok, Bounce
from braid.tools import ToolCallResult
from .errors import AgentError, AgentErrorKind
from .capabilities import ToolsCapability, ReplyCapability, Agent
from . import errors

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_TOOL_ITER = 5


### ~~~ FUNCTIONS ~~~ ###
def process_reply(
    state: State,
    tools_capability: ToolsCapability,
    reply: Reply,
) -> State:
    """
    Processes the reply from the LLM and updates the conversation state accordingly.
    This function if completed creates two new states, one for the LLM response and one
    for the tool call results.
    Args:
        state (State): The current state of the conversation.
        tools_capability (ToolsCapability): The capability to execute tool calls.
        reply (Reply): The reply from the LLM containing text, tool calls, and token
            usage information.
    Returns:
        State: The updated state of the conversation after processing the reply.
    """
    ### 1. complete the turn (pure) ###
    new_state = transitions.complete_turn(state, reply)

    ### 2. handle tool calls (impure) ###
    tool_call_responses: tuple[ToolCallResult, ...] = tools_capability(reply.tools)

    ### 3. append the new state to the conversation (pure) ###
    new_state = history.append_new_state(
        state=new_state,
        events=tool_call_responses,
    )

    return new_state


def run_turn(
    reply_capability: ReplyCapability,
    tools_capability: ToolsCapability,
    state: State,
    prompt: str,
) -> Result[State, AgentError]:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        reply_capability (ReplyCapability): The capability to send a prompt to the LLM
            and receive a reply.
        tools_capability (ToolsCapability): The capability to execute tool calls.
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
        ### 2.0. base case check [max tool iterations] (pure) ###
        if remaining <= 0:
            return Done(
                errors.create_agent_error(
                    kind=AgentErrorKind.MAX_TOOL_ITERATIONS,
                    message=f"Maximum tool iterations ({MAX_TOOL_ITER}) reached.",
                )
            )

        ### 2.1. make the request to the LLM (impure) ###
        reply_result = reply_capability(current_state)

        ### 2.2. base case check [error on reply] (pure) ###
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

        ### 2.3. process the reply (impure) ###
        new_state = process_reply(current_state, tools_capability, reply)

        ### 2.4. base case check [no tool calls] (pure) ###
        if len(reply.tools) == 0:
            return Done(Ok(new_state))

        ### 2.5. recursive case (pure) ###
        return Bounce(lambda: _turn(new_state, remaining - 1))

    return trampoline.run(_turn(pending_state, MAX_TOOL_ITER))


def make_agent(
    reply_capability: ReplyCapability,
    tools_capability: ToolsCapability,
) -> Agent:
    """
    Creates an agent function that can be used to run a turn of conversation with the
    LLM.
    Args:
        reply_capability (ReplyCapability): The capability to send a prompt to the LLM
            and receive a reply.
        tools_capability (ToolsCapability): The capability to execute tool calls.
    Returns:
        Agent: A function that takes a State and a prompt string, and returns a Result
            containing either a new State or an AgentError.
    """
    return partial(
        run_turn,
        reply_capability,
        tools_capability,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

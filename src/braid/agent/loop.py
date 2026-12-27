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
    """Record a model reply and run its requested tools.

    Args:
        state: Conversation sent to the model.
        execute_tools: Session operation that runs a batch in input order.
        reply: Assistant text, tool requests and usage from one model response.

    Returns:
        The conversation with the reply recorded. A nonempty batch adds a
        further state containing the corresponding tool results.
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
    """Append one prompt and follow model requests through their tool batches.

    Check cancellation before and after each model request. A running request
    or tool batch may finish before the agent observes cancellation.

    Args:
        session_capabilities: Model and tool operations shared across turns.
        turn_capabilities: Cancellation check for this submission.
        state: Conversation before the user submitted the prompt.
        prompt: Original text to append once.

    Returns:
        The conversation after a reply with no tool calls, or an agent error
        for cancellation, a failed model request or an exhausted request budget.
    """
    ### 1. Prepare the turn (pure) ###
    pending_state: State = transitions.prepare_turn(state, prompt)
    execute_tools: ToolsCapability = session_capabilities.tools_factory(
        turn_capabilities.decide
    )

    def _turn(current_state: State, remaining: int) -> Step[Result[State, AgentError]]:
        """Advance the agent by at most one model request.

        Args:
            current_state: Conversation including the prompt or latest tool results.
            remaining: Model requests still available, including this one.

        Returns:
            A completed outcome or a deferred step after processing a tool batch.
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
        new_state = process_reply(current_state, execute_tools, reply)

        ### 2.2. base case check [no tool calls] (pure) ###
        if len(reply.tools) == 0:
            return Done(Ok(new_state))

        ### 2.5. recursive case (pure) ###
        return Bounce(lambda: _turn(new_state, remaining - 1))

    return trampoline.run(_turn(pending_state, MAX_TOOL_ITER))


def make_agent(session_capabilities: SessionCapabilities) -> Agent:
    """Bind the session's model and tool operations to the turn runner.

    Args:
        session_capabilities: Operations shared by every turn in this session.

    Returns:
        An agent accepting turn capabilities, the current state and a prompt.
        Each invocation returns the updated conversation or an agent error.
    """
    return partial(run_turn, session_capabilities)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

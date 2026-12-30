"""Bind session resources and defer approval decisions to each turn."""

### ~~~ GLOBAL IMPORTS ~~~ ##
from concurrent.futures import ThreadPoolExecutor
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.agent import (
    ToolsCapabilityFactory,
    SessionCapabilities,
    ToolsCapability,
    WorkerLauncher,
    Agent,
    loop,
)
from braid.permissions import DecisionCapability, PermissionMatrix, middleware
from braid.tools import ToolRunner, execution
from .turn import TurnLauncher, launch_turn
from braid.startup import Resources
from braid.llm import request


### ~~~ FUNCTIONS ~~~ ###
def _make_tools_capability(
    executor: ThreadPoolExecutor,
    matrix: PermissionMatrix,
    runner: ToolRunner,
    decide: DecisionCapability,
) -> ToolsCapability:
    """Bind the current turn's approval callback to the tool runner.

    Args:
        executor: Tool executor shared by the session.
        matrix: Policy that allows, denies or requests approval for each tool.
        runner: Execute a single permitted call.
        decide: Request a decision for a call whose policy is ASK.

    Returns:
        A callable that waits for the batch and returns results in input order.
        Each denied call produces a tool error with its original call ID.
    """
    guarded_runner = middleware.with_permissions(matrix, decide, runner)
    return partial(execution.run_tool_calls_for_llm, executor, guarded_runner)


def _make_session_capabilities(
    executor: ThreadPoolExecutor,
    resources: Resources,
    permission_matrix: PermissionMatrix,
) -> SessionCapabilities:
    """Prepare the model request and tool factory shared by all turns.

    The client, tool registry, executor and policy live for the session.
    The factory takes a decision callback when a turn starts so tool calls
    use that turn's approval channel, even after a previous turn was cancelled.

    Args:
        executor: Session executor for tool calls.
        resources: Startup resources that supply the client and tool registry.
        permission_matrix: Policy for calls to registered tools.

    Returns:
        Session capabilities for requesting a reply and building a callable
        that runs tool batches for a single turn.
    """
    ### build the request reply ###
    request_reply = partial(
        request.request_reply,
        resources.tools,
        resources.client,
    )

    ### build the tool execution ###
    tool_runner = partial(
        execution.run_tool_call_for_llm,
        resources.tools,
    )
    tools_factory: ToolsCapabilityFactory = partial(
        _make_tools_capability,
        executor,
        permission_matrix,
        tool_runner,
    )

    return SessionCapabilities(
        request_reply=request_reply,
        tools_factory=tools_factory,
    )


def make_session_agent(
    executor: ThreadPoolExecutor,
    resources: Resources,
    permission_matrix: PermissionMatrix,
) -> Agent:
    """Build an agent that can serve successive turns in one session.

    Args:
        executor: Session executor for tool calls.
        resources: Startup resources that supply the client and tool registry.
        permission_matrix: Policy shared across the session's turns.

    Returns:
        An agent that accepts turn capabilities, conversation state and a prompt.
    """
    session_capabilities = _make_session_capabilities(
        executor, resources, permission_matrix
    )

    return loop.make_agent(session_capabilities)


def make_turn_launcher(agent: Agent, launch_worker: WorkerLauncher) -> TurnLauncher:
    """Bind the session's agent and worker launcher for the REPL.

    Args:
        agent: Agent shared by turns in this session.
        launch_worker: Start a worker and register it for session cleanup.

    Returns:
        A callable that takes the committed conversation and a new prompt.
        Each call starts a turn and returns a handle or a launch error.
    """
    return partial(
        launch_turn,
        agent,
        launch_worker,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

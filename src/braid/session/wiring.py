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
    """Create a ToolsCapability that runs tool calls with permission checks.
    Args:
        executor (ThreadPoolExecutor): The executor to run tool calls.
        matrix (PermissionMatrix): The permission matrix to check permissions.
        runner (ToolRunner): The tool runner to execute tool calls.
        decide (DecisionCapability): The decision capability to make permission decisions.
    Returns:
        ToolsCapability: A ToolsCapability that runs tool calls with permission checks.
    """
    guarded_runner = middleware.with_permissions(matrix, decide, runner)
    return partial(execution.run_tool_calls_for_llm, executor, guarded_runner)


def _make_session_capabilities(
    executor: ThreadPoolExecutor,
    resources: Resources,
    permission_matrix: PermissionMatrix,
) -> SessionCapabilities:
    """
    helper method to build the session capabilities with the executor and tools
    Args:
        executor (ThreadPoolExecutor): The executor to run tool calls.
        resources (Resources): The resources to use for the session.
        permission_matrix (PermissionMatrix): The permission matrix to check permissions.
    Returns:
        SessionCapabilities: A dataclass containing the request_reply and
        tools_factory functions.
    Notes:
        Tool execution is constructed in two stages because its dependencies have
        different lifetimes. The executor, tool registry and permission matrix are
        shared across the session, while the decision capability belongs to an
        individual turn. Deferring its binding ensures each turn uses its own approval
        channel and can be cancelled independently.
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
    """Create an Agent that can handle a session with the given executor and resources.

    Args:
        executor (ThreadPoolExecutor): The executor to run tool calls.
        resources (Resources): The resources to use for the session.
        permission_matrix (PermissionMatrix): The permission matrix to check permissions.

    Returns:
        Agent: An Agent that can handle a session with the given executor and resources.
    """
    session_capabilities = _make_session_capabilities(
        executor, resources, permission_matrix
    )

    return loop.make_agent(session_capabilities)


def make_turn_launcher(agent: Agent, launch_worker: WorkerLauncher) -> TurnLauncher:
    """
    Create a TurnLauncher that can launch turns with the given agent and worker
    launcher.
    Args:
        agent (Agent): The agent to use for the turn.
        launch_worker (WorkerLauncher): The worker launcher to use for the turn.
    Returns:
        TurnLauncher: A TurnLauncher that can launch turns with the given agent and
        worker launcher.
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

### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import ThreadPoolExecutor
from typing import Sequence, Any
from functools import partial


### ~~~ LOCAL IMPORTS ~~~ ###
from .model import ToolCallResult, ToolRunner, ToolCall, Tool
from .errors import ToolErrorKind, ToolError, create_tool_error
from braid.fp import Result, result, Ok, Err
from .paths import PathResolver, with_workspace
from . import registry, errors


### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def _run_tool_call(tool: Tool, tool_call: ToolCall) -> Result[Any, ToolError]:
    """
    Invoke a registered tool with the arguments supplied by the model.
    Args:
        tool: Registered callable and its declaration.
        tool_call: Requested call with decoded keyword arguments.
    Returns:
        The tool's return value wrapped in Ok or an execution error in Err.
    """
    ### get the function and arguments from the tool and tool call ###
    func = tool.func
    args = tool_call.args

    ### make the function call and handle any exceptions ###
    try:
        output = func(**args)
        return Ok(output)
    except Exception as e:
        return errors.create_tool_error(
            kind=ToolErrorKind.TOOL_EXECUTION_FAILURE,
            message=f"Tool '{tool.name}' execution failed with error: {e}",
        )


def run_tool_call(tool: Tool, tool_call: ToolCall) -> ToolCallResult:
    """
    Execute a registered tool with the arguments supplied by the model while preserving
    its identifier.
    Args:
        tool: Registered callable and its declaration.
        tool_call: Requested call with decoded keyword arguments.
    Returns:
        A ToolCallResult pairing the original ID with the tool output or an execution
        error wrapped in Err.
    """
    tool_call_result = _run_tool_call(tool, tool_call)
    return ToolCallResult(call_id=tool_call.call_id, result=tool_call_result)


def _unknown_tool_runner(tool_call: ToolCall) -> ToolCallResult:
    """
    Handle the case where a tool call is made to a tool that is not registered in the
    current session. This function returns a ToolCallResult with an error indicating
    that the tool is unknown.
    Args:
        tool_call: The ToolCall object representing the call to the unknown tool.
    Returns:
        A ToolCallResult pairing the original ID with an error indicating that the
        tool is not registered.
    """
    return ToolCallResult(
        tool_call.call_id,
        result=create_tool_error(
            kind=ToolErrorKind.TOOL_NOT_FOUND,
            message=f"Tool '{tool_call.name}' is not registered in the current session.",
        ),
    )


def run_tool_call_for_llm(
    tools_registry: list[Tool], tool_call: ToolCall
) -> ToolCallResult:
    """
    Resolve and execute one call while preserving its identifier.
    Args:
        tool_call: Requested name, arguments and call ID.
        tools_registry: Tools available to this session.
    Returns:
        A ToolCallResult pairing the original ID with the tool output or a
        lookup or execution error wrapped in Err.
    """
    ### find the tool in the registry ###
    tool_result = registry.find_tool(tool_call.name, tools_registry)

    ### if the tool was found, run the tool call ###
    return result.fold(
        tool_result,
        on_ok=lambda found_tool: run_tool_call(found_tool, tool_call),
        on_err=lambda e: ToolCallResult(
            call_id=tool_call.call_id,
            result=Err(e),
        ),
    )


def run_tool_calls_for_llm(
    executor: ThreadPoolExecutor,
    runner: ToolRunner,
    tool_calls: Sequence[ToolCall],
) -> tuple[ToolCallResult, ...]:
    """
    Submit a batch of calls and wait for its ordered results.
    The executor controls concurrency. The current session uses one tool
    worker, so calls run sequentially. This operation waits for the entire
    batch and does not check the turn's cancellation event between calls.
    Args:
        executor: Tool executor owned by the session.
        runner: Tool runner that resolves and executes one call.
        tool_calls: Calls requested by one model reply.
    Returns:
        A tuple in request order, with each call ID paired with its output
        or tool error. An empty batch returns an empty tuple.
    """
    ### run the mapper ###
    outcomes = executor.map(runner, tool_calls)

    return tuple(outcomes)


def make_tool_runner(tools_registry: list[Tool], resolver: PathResolver) -> ToolRunner:
    """
    Create a tool runner that resolves workspace paths and executes registered tools.
    Args:
        tools_registry: A list of registered tools available for execution.
        resolver: A function that resolves workspace paths for tool calls.
    Returns:
        ToolRunner: A callable that takes a ToolCall and returns a ToolCallResult,
            resolving workspace paths and executing the appropriate tool.
    """
    runner_registry: dict[str, ToolRunner] = {
        t.name: with_workspace(
            resolver=resolver,
            tool=t,
            runner=partial(run_tool_call, t),
        )
        for t in tools_registry
    }

    def dispatcher(tool_call: ToolCall) -> ToolCallResult:
        selected_runner = runner_registry.get(tool_call.name, _unknown_tool_runner)
        return selected_runner(tool_call)

    return dispatcher


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

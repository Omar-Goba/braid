### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any, Sequence

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import Tool, ToolCall, ToolCallResult
from .errors import ToolError, ToolErrorKind
from braid.fp import Result, Ok, result
from . import errors, registry


### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def _run_tool_call(tool: Tool, tool_call: ToolCall) -> Result[Any, ToolError]:
    """Invoke a registered tool with the arguments supplied by the model.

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


def run_tool_call_for_llm(
    tool_call: ToolCall, tools_registry: list[Tool]
) -> ToolCallResult:
    """Resolve and execute one call while preserving its identifier.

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
    outcome = result.bind(
        tool_result,
        lambda found_tool: _run_tool_call(found_tool, tool_call),
    )

    return ToolCallResult(
        call_id=tool_call.call_id,
        result=outcome,
    )


def run_tool_calls_for_llm(
    executor: ThreadPoolExecutor,
    tools_registry: list[Tool],
    tool_calls: Sequence[ToolCall],
) -> tuple[ToolCallResult, ...]:
    """Submit a batch of calls and wait for its ordered results.

    The executor controls concurrency. The current session uses one tool
    worker, so calls run sequentially. This operation waits for the entire
    batch and does not check the turn's cancellation event between calls.

    Args:
        executor: Tool executor owned by the session.
        tools_registry: Registered tools available for lookup.
        tool_calls: Calls requested by one model reply.

    Returns:
        A tuple in request order, with each call ID paired with its output
        or tool error. An empty batch returns an empty tuple.
    """
    ### prepare the ordinary tool call runner ###
    run_call = partial(run_tool_call_for_llm, tools_registry=tools_registry)

    ### run the mapper ###
    outcomes = executor.map(run_call, tool_calls)

    return tuple(outcomes)


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

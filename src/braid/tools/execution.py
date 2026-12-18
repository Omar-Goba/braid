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
    """
    Executes a tool call by invoking the corresponding function with the provided
    arguments. The function is called with the arguments extracted from the tool's
    declaration. If the function call is successful, the result is returned as an Ok
    result. If an error occurs during the function call, a ToolError is returned.
    Args:
        tool (Tool): The Tool object containing the function to call and its
            declaration.
        tool_call (ToolCall): The ToolCall object containing the arguments for the
            function call.
    Returns:
        Result[Any, ToolError]: A Result object containing either the result of the
            function call or a ToolError object if an error occurred.
    Note:
        This Function is INPURE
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
    """
    Executes a tool call for the LLM by finding the corresponding tool in the registry
    and invoking the function with the provided arguments. The result of the tool
    call is returned as a ToolCallResult object, which contains the call ID and the
    result of the function call. If the tool is not found in the registry or if an
    error occurs during the function call, a ToolError is returned in the result.
    Args:
        tool_call (ToolCall): The ToolCall object containing the name of the tool to call
            and the arguments for the function call.
        tools_registry (list[Tool]): The list of available tools in the registry.
    Returns:
        ToolCallResult: A ToolCallResult object containing the call ID and the result
            of the function call, which is either an Ok result or a ToolError.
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
    tool_calls: Sequence[ToolCall],
    tools_registry: list[Tool],
) -> tuple[ToolCallResult, ...]:
    """
    Executes multiple tool calls for the LLM concurrently using a ThreadPoolExecutor.
    Each tool call is processed by finding the corresponding tool in the registry and
    invoking the function with the provided arguments. The results of the tool calls
    are returned as a tuple of ToolCallResult objects, which contain the call IDs and
    the results of the function calls. If a tool is not found in the registry or if an
    error occurs during a function call, a ToolError is returned in the corresponding
    ToolCallResult.
    Args:
        executor (ThreadPoolExecutor): The ThreadPoolExecutor used to execute the tool
            calls concurrently.
        tool_calls (sequence[ToolCall]): A sequence of ToolCall objects containing the
            names of the tools to call and the arguments for the function calls.
        tools_registry (list[Tool]): The list of available tools in the registry.
    Returns:
        tuple[ToolCallResult, ...]: A tuple of ToolCallResult objects containing the
            call IDs and the results of the function calls, which are either Ok results
            or ToolErrors.
    Note:
        This Function currently awaits the entire batch of tool calls to complete before
        returning the results. In the future, it may be modified to return results as
        they become available. This is a TODO.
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

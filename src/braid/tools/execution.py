### ~~~ GLOBAL IMPORTS ~~~ ###
from typing import Any

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.core.errors import ToolError, ToolErrorKind, create_tool_error
from .model import Tool, ToolCall, ToolCallResult
from braid.fp import Result, Ok, result
from . import registry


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
        return create_tool_error(
            kind=ToolErrorKind.TOOL_EXECUTION_FAILURE,
            message=f"Tool '{tool.name}' execution failed with error: {e}",
        )


def run_tool_call_for_llm(tool: ToolCall, tools_registry: list[Tool]) -> ToolCallResult:
    """
    Executes a tool call for the LLM by finding the corresponding tool in the registry
    and invoking the function with the provided arguments. The result of the tool
    call is returned as a ToolCallResult object, which contains the call ID and the
    result of the function call. If the tool is not found in the registry or if an
    error occurs during the function call, a ToolError is returned in the result.
    Args:
        tool (ToolCall): The ToolCall object containing the name of the tool to call
            and the arguments for the function call.
        tools_registry (list[Tool]): The list of available tools in the registry.
    Returns:
        ToolCallResult: A ToolCallResult object containing the call ID and the result
            of the function call, which is either an Ok result or a ToolError.
    """
    ### find the tool in the registry ###
    tool_result = registry.find_tool(tool.name, tools_registry)

    ### if the tool was found, run the tool call ###
    outcome = result.bind(
        tool_result,
        lambda found_tool: _run_tool_call(found_tool, tool),
    )

    return ToolCallResult(
        call_id=tool.call_id,
        result=outcome,
    )


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/


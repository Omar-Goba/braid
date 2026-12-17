### ~~~ GLOBAL IMPORTS ~~~ ###
from typing import Callable, Any, get_type_hints
from pydantic import TypeAdapter
import inspect


### ~~~ LOCAL IMPORTS ~~~ ###
from braid.fp import Result, Ok, result, trampoline, Step, Done, Bounce
from .errors import ToolError, ToolErrorKind
from .builtin import get_current_time
from .model import Tool
from . import errors

### ~~~ TYPE DEFINITION ~~~ ###


### ~~~ FUNCTIONS ~~~ ###
def construct_declaration(
    func: Callable[..., Any],
) -> Result[dict[str, Any], ToolError]:
    """
    Builds a tool dictionary from a given function, including its name, type,
    description, and parameters. The parameters are extracted from the function's
    signature and type hints.
    Args:
        func (Callable[..., Any]): The function to build the tool from.
    Returns:
        Result[dict[str, Any], ToolError]: A Result object containing either the
            tool dictionary or a ToolError object if an error occurred.
    """
    ### get all the neccessary information about the function ###
    func_name = func.__name__
    func_signature = inspect.signature(func)
    func_docstring = func.__doc__ or ""

    ### safely get the type hints for the function ###
    try:
        func_type_hints = get_type_hints(func)
    except TypeError as e:
        return errors.create_tool_error(
            kind=ToolErrorKind.INVALID_TOOL,
            message=f"Failed to get type hints for function '{func_name}': {e}",
        )

    ### build the fields ###
    properties = {}
    required_fields = []
    for param_name in func_signature.parameters.keys():
        """
        For each parameter in the function signature, we will:
        1. Get the parameter type from the type hints if available.
        2. Convert the parameter type to a string representation.
        3. Add the parameter to the properties dictionary.
        """
        ## get the parameter type from type hints if available ##
        param_type = func_type_hints.get(param_name, Any)

        ## convert the parameter type to a string representation ##
        schema = TypeAdapter(param_type).json_schema()
        schema.pop("title", None)  # Remove the title if present
        properties[param_name] = schema

        ## add all parameters to the required fields list ##
        required_fields.append(
            param_name
        )  # TODO: make this optional if the parameter has a default value

    ### build the tool dictionary ###
    declaration: dict[str, Any] = {
        "name": func_name,
        "type": "function",
        "description": func_docstring,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required_fields,
            "additionalProperties": False,
        },
        "strict": True,
    }

    ### wrap the tool dictionary in a Result object and return it ###
    result: Result[dict[str, Any], ToolError] = Ok(declaration)

    return result


def get_tool_registry() -> Result[list[Tool], ToolError]:
    """
    Returns a registry of available tools for the LLM, mapping tool names to their
    corresponding function and tool dictionary. The tools are defined in the
    `functions` list, and their names and tool dictionaries are generated using the
    `tool_builder` function.
    Args:
        None
    Returns:
        Result[list[Tool], ToolError]: A Result object containing either a list of
            Tool objects or a ToolError object if an error occurred.
    """
    ### this is the only list that defines the tools available to the LLM ###
    functions = [get_current_time]

    ### get the names ###
    names = [func.__name__ for func in functions]

    ### get the tools ###
    tools = result.traverse(functions, construct_declaration)

    ### map the tools cuz its the only monad we have from the inputs ###
    return result.map(
        tools,
        lambda declarations: [
            Tool(name=name, func=func, declaration=tool)
            for name, func, tool in zip(names, functions, declarations)
        ],
    )


def _find_tool(tool_name: str, tools_registry: list[Tool]) -> Result[Tool, ToolError]:
    """
    Finds a tool in the tool registry by its name using a trampoline-based recursive
    approach. This function is designed to avoid stack overflow issues that can arise
    from deep recursion by using a trampoline to manage the recursive calls.
    Args:
        tool_name (str): The name of the tool to find.
        tools_registry (list[Tool]): The list of available tools.
    Returns:
        Result[Tool, ToolError]: A Result object containing either the found Tool
            object or a ToolError object if the tool was not found.
    """

    def search(index: int) -> Step[Result[Tool, ToolError]]:
        """"""
        ### base case ###
        if index >= len(tools_registry):
            return Done(
                errors.create_tool_error(
                    kind=ToolErrorKind.TOOL_NOT_FOUND,
                    message=f"Tool '{tool_name}' not found in the registry.",
                )
            )

        ### found the tool, return it wrapped in a Done ###
        if tool_name == tools_registry[index].name:
            return Done(Ok(tools_registry[index]))

        ### the recurssive call ###
        return Bounce(lambda: search(index + 1))

    ### run the bouncer and return the result ###
    return trampoline.run(search(0))


def find_tool(tool_name: str, tools_registry: list[Tool]) -> Result[Tool, ToolError]:
    """
    Finds a tool in the tool registry by its name.
    Args:
        tool_name (str): The name of the tool to find.
        tools_registry (list[Tool]): The list of available tools.
    Returns:
        Result[Tool, ToolError]: A Result object containing either the found Tool
            object or a ToolError object if the tool was not found.
    """
    for tool in tools_registry:
        if tool.name == tool_name:
            return Ok(tool)
    return errors.create_tool_error(
        kind=ToolErrorKind.TOOL_NOT_FOUND,
        message=f"Tool '{tool_name}' not found in the registry.",
    )


def prepare_tools_for_llm(tools: list[Tool]) -> list[dict[str, Any]]:
    """
    Prepares the tools for use with the LLM by extracting their declarations.
    Args:
        tools (list[Tool]): A list of Tool objects to prepare for the LLM.
    Returns:
        list[dict[str, Any]]: A list of tool declarations as dictionaries.
    """
    return [tool.declaration for tool in tools]


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

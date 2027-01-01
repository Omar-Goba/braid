### ~~~ GLOBAL IMPORTS ~~~ ###
# None

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.tools import ToolCall, ToolCallResult, ToolRunner, errors, ToolErrorKind
from .model import DecisionCapability, PermissionMatrix, Permission
from .policy import resolve_permission


### ~~~ FUNCTIONS ~~~ ###
def with_permissions(
    matrix: PermissionMatrix,
    decide: DecisionCapability,
    runner: ToolRunner,
) -> ToolRunner:
    """
    A wrapper function that enforces permissions for tool calls based on a
    permission matrix and a decision capability. This is an endomorphism function
    this is key as itll allow us to later compose this with other middleware
    functions.
    Args:
        matrix (PermissionMatrix): A dictionary mapping tool names to their
            corresponding permissions (ALLOW, ASK, DENY).
        decide (DecisionCapability): A callable that takes a ToolCall and returns
            a boolean indicating whether the tool call is allowed or denied when
            the permission is set to ASK.
        runner (ToolRunner): The original tool runner function that executes the
            tool call.
    Returns:
        ToolRunner: A new tool runner function that enforces the specified
            permissions before executing the original tool runner.
    """

    def wrapper(tool_call: ToolCall) -> ToolCallResult:
        """"""
        ### get the actual permission from the matrix ###
        tool_name: str = tool_call.name
        permission = resolve_permission(matrix, tool_name)

        ### happy path first ###
        if permission == Permission.ALLOW or (
            permission == Permission.ASK and decide(tool_call)
        ):  # using short circute
            return runner(tool_call)

        return ToolCallResult(
            call_id=tool_call.call_id,
            result=errors.create_tool_error(
                ToolErrorKind.PERMISSION_DENIED,
                f"Permission denied for tool '{tool_name}'",
            ),
        )

    return wrapper


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

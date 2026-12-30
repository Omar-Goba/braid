### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import replace
from collections.abc import Callable
from functools import partial
from pathlib import Path


### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import create_tool_error, ToolErrorKind, ToolError
from .model import ToolCallResult, ToolRunner, ToolCall, Tool
from braid.fp import Result, result, Ok


### ~~~ TYPE DEFINITION ~~~ ###
type WorkspacePath = str
type PathResolver = Callable[[Path], Result[Path, ToolError]]


### ~~~ FUNCTIONS ~~~ ###
def resolve_workspace_path(
    workspace_root: Path, requested_path: Path
) -> Result[Path, ToolError]:
    """
    Resolves a requested path relative to a workspace root, ensuring that the resolved
    path is within the workspace. If the resolved path is outside the workspace or if
    there is an error during resolution, a ToolError is returned.
    Args:
        workspace_root (Path): The root directory of the workspace.
        requested_path (Path): The path requested by the user, which may be relative
            or absolute.
    Returns:
        Result[Path, ToolError]: An Ok result containing the resolved path if it is
            valid and within the workspace, or an Err result containing a ToolError
            if the path is invalid or outside the workspace.
    """
    invalid_path = partial(
        create_tool_error,
        kind=ToolErrorKind.INVALID_PATH,
    )
    ### resolve the path ###
    try:
        root = workspace_root.resolve(strict=True)
        if not root.is_dir():
            return invalid_path(
                message=f"Workspace root '{workspace_root}' is not a valid directory."
            )
        target = (root / requested_path).resolve(strict=False)
    except (OSError, ValueError) as e:
        return invalid_path(
            message=f"Failed to resolve path '{requested_path}': {e}",
        )

    ### check if the resolved path is within the workspace ###
    if not target.is_relative_to(root):
        return invalid_path(
            message=f"Resolved path is outside the workspace '{workspace_root}'",
        )

    return Ok(target)


def capture_cwd_resolver() -> Result[PathResolver, ToolError]:
    """
    Captures the current working directory and returns a resolver function that
    resolves paths relative to this directory. If the current working directory
    cannot be determined, a ToolError is returned.
    Args:
        None
    Returns:
        Result[PathResolver, ToolError]: An Ok result containing the resolver
            function if successful, or an Err result containing a ToolError if
            the current working directory cannot be determined.
    """
    try:
        cwd = Path.cwd()
        return Ok(partial(resolve_workspace_path, cwd))
    except OSError as e:
        return create_tool_error(
            kind=ToolErrorKind.INVALID_PATH,
            message=f"Failed to capture current working directory: {e}",
        )


def resolve_tool_paths(
    resolver: PathResolver, tool: Tool, tool_call: ToolCall
) -> Result[ToolCall, ToolError]:
    """
    Resolves all workspace parameters for a tool call using the provided resolver.
    Args:
        resolver (PathResolver): A function that resolves a Path to a Result[Path, ToolError].
        tool (Tool): The tool for which the paths are being resolved.
        tool_call (ToolCall): The tool call containing the arguments to be resolved.
    Returns:
        Result[ToolCall, ToolError]: An Ok result containing the updated ToolCall with
            resolved paths if successful, or an Err result containing a ToolError if
            any parameter value is invalid or cannot be resolved.
    """

    def _resolve_param(param_name: str) -> Result[tuple[str, str], ToolError]:
        """
        Resolves a single workspace parameter for a tool call using the provided
        resolver. We return a tuple cuz we will be constructing a dict thatll replace
        the values in the tool_call.args dict.
        Args:
            param_name (str): The name of the parameter to resolve.
        Returns:
            Result[tuple[str, str], ToolError]: An Ok result containing a tuple of
                the parameter name and its resolved path as a string if successful,
                or an Err result containing a ToolError if the parameter value is
                invalid or cannot be resolved.
        """
        value = tool_call.args.get(param_name)
        if not (isinstance(value, str) and value):
            return create_tool_error(
                ToolErrorKind.INVALID_PATH,
                message=f"Tool '{tool.name}' expects a string path for parameter '{param_name}', but got: {value}",
            )
        path = Path(value)
        resolved_path: Result[Path, ToolError] = resolver(path)
        return result.map(resolved_path, lambda p: (param_name, str(p)))

    ### resolve all workspace parameters for the tool call ###
    resolved = result.traverse(list(tool.workspace_params), _resolve_param)

    ### replace the resolved paths in the tool call arguments ###
    return result.map(
        resolved,
        lambda pairs: replace(
            tool_call,
            args=tool_call.args | dict(pairs),  # right hand side wins
        ),
    )


def with_workspace(
    resolver: PathResolver, tool: Tool, runner: ToolRunner
) -> ToolRunner:
    """
    A wrapper function that resolves workspace paths for a tool call before executing
    the original tool runner. This is an endomorphism function that allows for
    composition with other middleware functions.
    Args:
        resolver (PathResolver): A function that resolves a Path to a Result[Path, ToolError].
        tool (Tool): The tool for which the paths are being resolved.
        runner (ToolRunner): The original tool runner function that executes the
            tool call.
    Returns:
        ToolRunner: A new tool runner function that resolves workspace paths before
            executing the original tool runner.
    """

    def wrapper(tool_call: ToolCall) -> ToolCallResult:
        """"""
        resolved = resolve_tool_paths(resolver, tool, tool_call)
        return result.fold(
            resolved,
            lambda r: runner(r),
            lambda e: ToolCallResult(call_id=tool_call.call_id, result=e),
        )

    return wrapper


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

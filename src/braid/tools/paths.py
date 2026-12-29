### ~~~ GLOBAL IMPORTS ~~~ ###
from functools import partial
from pathlib import Path


### ~~~ LOCAL IMPORTS ~~~ ###
from .errors import create_tool_error, ToolErrorKind, ToolError
from braid.fp import Result, Ok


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
            message=f"Resolved path '{target}' is outside the workspace '{workspace_root}'",
        )

    return Ok(target)


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

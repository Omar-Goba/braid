### ~~~ GLOBAL IMPORTS ~~~ ###
# None

### ~~~ LOCAL IMPORTS ~~~ ###
from .model import PermissionMatrix, Permission


### ~~~ FUNCTIONS ~~~ ###
def resolve_permission(
    permission_matrix: PermissionMatrix, tool_name: str
) -> Permission:
    """
    Resolves the permission for a given tool based on the provided permission matrix.
    Args:
        permission_matrix (PermissionMatrix): The permission matrix containing tool permissions.
        tool_name (str): The name of the tool for which to resolve the permission.
    Returns:
        Permission: The resolved permission for the specified tool. If the tool is not
        found in the matrix, it defaults to Permission.DENY.
    """
    return permission_matrix.get(tool_name, Permission.DENY)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

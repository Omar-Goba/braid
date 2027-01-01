### ~~~ GLOBAL IMPORTS ~~~ ###
from sys import stderr, stdout

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.startup import bootstrap as startup
from braid.session import runtime
from braid.fp import result


### ~~~ TMP ~~~ ###
from braid.permissions import PermissionMatrix, Permission

permission_matrix: PermissionMatrix = {
    "get_current_time": Permission.ALLOW,
    "list_directory": Permission.ALLOW,
    "search_content": Permission.ASK,
    "search_files": Permission.ALLOW,
    "create_file": Permission.ASK,
    "delete_file": Permission.DENY,
    "git_status": Permission.ALLOW,
    "read_file": Permission.ASK,
    "edit_file": Permission.ASK,
    "git_diff": Permission.ASK,
}
### ~~~ TMP ~~~ ###


### ~~~ FUNCTIONS ~~~ ###
def main() -> int:
    """Run the interactive CLI and return its exit code."""
    ### check for interactive terminal ###
    if not stdout.isatty():
        print("Braid requires an interactive terminal.", file=stderr)
        return 1

    ### bootstrap the application ###
    startup_result = startup.bootstrap()
    if not result.is_ok(startup_result):
        error = startup_result.error
        print(f"Startup failed: {error.message}", file=stderr)
        return 1
    resources = startup_result.value

    ### run the session ###
    session_result = runtime.run(resources, permission_matrix)

    ### handle the result ###
    if not result.is_ok(session_result):
        print(f"Session failed: {session_result.error.message}", file=stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

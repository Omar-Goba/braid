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
    "read_file": Permission.ASK,
    "git_diff": Permission.DENY,
}
### ~~~ TMP ~~~ ###


### ~~~ FUNCTIONS ~~~ ###
def main() -> int:
    """Run the interactive CLI and return its exit code."""
    ### bootstrap the application ###
    startup_results = startup.bootstrap()
    if not result.is_ok(startup_results):
        error = startup_results.error
        print(f"Startup failed: {error.message}", file=stderr)
        return 1
    resources = startup_results.value

    ### check for interactive terminal ###
    if not stdout.isatty():
        print("Braid requires an interactive terminal.", file=stderr)
        return 1

    ### run the session ###
    session_result = runtime.run_session(resources, permission_matrix)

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

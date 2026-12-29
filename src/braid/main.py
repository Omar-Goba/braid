### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import ThreadPoolExecutor
from sys import stderr, stdout
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.agent import (
    WorkerLauncher,
    AgentError,
    worker,
    Agent,
)
from braid.terminal import (
    input as keyboard,
    TerminalError,
    screen,
)
from braid.session import wiring, repl
from braid.fp import result, Result
from braid.startup import bootstrap as startup, Resources

from braid.permissions import PermissionMatrix, Permission

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_WORKER_THREADS = 1
SHUTDOWN_TIMEOUT = 5.0

### ~~~ TMP ~~~ ###
permission_matrix: PermissionMatrix = {
    "get_current_time": Permission.ALLOW,
    "list_directory": Permission.ALLOW,
    "read_file": Permission.ASK,
    "git_diff": Permission.DENY,
}
### ~~~ TMP ~~~ ###


### ~~~ FUNCTIONS ~~~ ###
def run_session(resources: Resources) -> Result[None, TerminalError | AgentError]:
    """Run one chat session with a shared tool executor and a turn launcher.

    Restore the terminal before attempting worker cleanup. The worker join
    has a timeout. Exiting the executor can still wait for outstanding tools.

    Args:
        resources: Initial state, client, assets and tools assembled at startup.

    Returns:
        Ok(None) on normal exit, a TerminalError on terminal failure, or an
        AgentError if the last worker fails to stop in time. A shutdown
        timeout takes priority when both operations return errors.
    """

    ### introduce the executor context ###
    with ThreadPoolExecutor(max_workers=MAX_WORKER_THREADS) as executor:
        ### compose the agent and tools ###
        agent: Agent = wiring.make_session_agent(executor, resources, permission_matrix)

        def run_terminal(
            launch_worker: WorkerLauncher,
        ) -> Result[None, TerminalError]:
            """Run the chat loop on the alternate screen with temporary SIGINT handling.

            Args:
                launch_worker: Session launcher to bind to the chat loop.

            Returns:
                The terminal loop's result, or an error entering or restoring the screen.
            """
            ### partial the main loop with the current state and terminal assets ###
            run_chat = partial(
                repl.run,
                launch_worker=launch_worker,
                state=resources.state,
                terminal_assets=resources.assets.terminal_assets,
                agent=agent,
            )
            ### run the terminal loop and return its result ###
            return screen.with_alternate_screen(
                lambda: keyboard.with_interrupts(run_chat)
            )

        ### run the terminal loop with a worker thread ###
        return worker.with_worker(run_terminal, timeout=SHUTDOWN_TIMEOUT)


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
    session_result = run_session(resources)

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

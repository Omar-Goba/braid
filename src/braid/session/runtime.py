### ~~~ GLOBAL IMPORTS ~~~ ###
from concurrent.futures import ThreadPoolExecutor
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.terminal import (
    input as keyboard,
    TerminalError,
    screen,
)
from braid.agent import (
    WorkerLauncher,
    AgentError,
    worker,
    Agent,
)
from braid.permissions import PermissionMatrix
from braid.startup import Resources
from braid.fp import Result
from . import wiring, repl

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_WORKER_THREADS = 1
SHUTDOWN_TIMEOUT = 5.0


### ~~~ FUNCTIONS ~~~ ###
def run_session(
    resources: Resources, permission_matrix: PermissionMatrix
) -> Result[None, TerminalError | AgentError]:
    """Run one chat session with a shared tool executor and a turn launcher.

    Restore the terminal before attempting worker cleanup. The worker join
    has a timeout. Exiting the executor can still wait for outstanding tools.

    Args:
        resources: Initial state, client, assets and tools assembled at startup.
        permission_matrix: Permissions for the session's tools.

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


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

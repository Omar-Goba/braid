"""Manage the terminal, turn worker and tool executor for one session."""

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
from .turn import TurnLauncher
from .wiring import make_turn_launcher, make_session_agent
from .repl import run as repl_run

### ~~~ STATE MANAGEMENT ~~~ ###
MAX_TOOL_WORKERS = 1
WORKER_JOIN_TIMEOUT = 5.0


### ~~~ FUNCTIONS ~~~ ###
def run(
    resources: Resources, permission_matrix: PermissionMatrix
) -> Result[None, TerminalError | AgentError]:
    """Run an interactive session on the main thread.

    Restore the interrupt handler and screen before waiting for the last
    worker so a slow shutdown leaves the terminal usable. The join timeout
    bounds the worker wait. The executor can still wait for running tools.

    Args:
        resources: Initial conversation, client, assets and registered tools.
        permission_matrix: Per-tool policy shared by all turns in this session.

    Returns:
        Ok(None) on normal exit or Err with a terminal or worker cleanup
        error. A worker timeout takes priority over a returned terminal error.
    """

    ### introduce the executor context ###
    with ThreadPoolExecutor(max_workers=MAX_TOOL_WORKERS) as executor:
        agent: Agent = make_session_agent(executor, resources, permission_matrix)

        def run_terminal(launch_worker: WorkerLauncher) -> Result[None, TerminalError]:
            """Bind the turn launcher and run the REPL on the alternate screen.

            Args:
                launch_worker: Start a worker and register it for session cleanup.

            Returns:
                The REPL result or an error entering or restoring the screen.
                A restoration error takes priority over a returned REPL error.
            """
            turn_launcher: TurnLauncher = make_turn_launcher(agent, launch_worker)
            run_chat = partial(
                repl_run,
                turn_launcher=turn_launcher,
                state=resources.state,
                terminal_assets=resources.assets.terminal_assets,
            )
            return screen.with_alternate_screen(
                lambda: keyboard.with_interrupts(run_chat)
            )

        return worker.with_worker(run_terminal, timeout=WORKER_JOIN_TIMEOUT)


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

"""Launch a single agent turn and expose its controls to the REPL."""

### ~~~ GLOBAL IMPORTS ~~~ ##
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from threading import Event

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.agent import (
    TurnCapabilities,
    AgentInvocation,
    WorkerLauncher,
    AgentError,
    Agent,
)
from braid.permissions import ApprovalChannel, ApprovalPoll, approval
from braid.conversation import State
from braid.fp import Result, result


### ~~~ TYPE DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class TurnHandle:
    """Controls for one background turn.

    Attributes:
        poll: Wait up to the given number of seconds for the outcome. A timeout
            returns None. The caller can receive the outcome only once.
        cancel: Request cancellation and deny unresolved approval requests.
        poll_approval: Take the next approval request without blocking, or
            return None if none is pending or the channel is closed.
    """

    poll: Callable[[float], Result[State, AgentError] | None]
    cancel: Callable[[], None]
    poll_approval: ApprovalPoll


type TurnLauncher = Callable[[State, str], Result[TurnHandle, AgentError]]


### ~~~ FUNCTIONS ~~~ ###
def launch_turn(
    agent: Agent,
    launch_worker: WorkerLauncher,
    state: State,
    prompt: str,
) -> Result[TurnHandle, AgentError]:
    """Start a background turn with its own cancellation event and approval channel.

    Each launch gets fresh resources so cancelling one turn leaves later turns
    unaffected. The agent and the returned handle share those resources for
    the lifetime of the turn.

    Args:
        agent: Agent configured for this session.
        launch_worker: Start the prepared invocation and register its cleanup.
        state: Committed conversation before the new prompt. The agent appends
            the prompt when it prepares the first model request.
        prompt: User text for this turn.

    Returns:
        Ok with a TurnHandle if the worker started, or Err if launch failed.
        Poll the handle for the eventual success or failure of the turn.
    """
    cancellation_event = Event()
    approval_channel: ApprovalChannel = approval.make_approval_channel()

    def request_cancellation() -> None:
        """Signal cancellation and release tools waiting for a decision.

        Closing the channel denies pending and future requests for this turn.
        A running tool or model request may still take time to finish.
        """
        cancellation_event.set()
        approval_channel.close()

    turn_capabilities = TurnCapabilities(
        is_cancelled=cancellation_event.is_set,
        decide=approval_channel.decide,
    )

    agent_invocation: AgentInvocation = partial(
        agent,
        turn_capabilities,
        state,
        prompt,
    )

    worker_handle_result = launch_worker(agent_invocation, request_cancellation)

    return result.map(
        worker_handle_result,
        lambda worker_handle: TurnHandle(
            poll=worker_handle.poll,
            cancel=worker_handle.cancel,
            poll_approval=approval_channel.poll_approval,
        ),
    )


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

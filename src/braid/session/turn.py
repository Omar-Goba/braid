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
    """Operations on one background turn.
    Attributes:
        poll: Wait up to the supplied seconds for the single outcome. Receiving
            the outcome removes it from the queue. A timeout returns None.
        cancel: Request cooperative cancellation of the turn.
        poll_approval: Poll for a pending approval request, if any.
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
    """Launch a turn in the background with cooperative cancellation and approval
    polling.
    Does the following:
        1. Creates a cancellation event and an approval channel.
        2. Defines a request_cancellation function that sets the cancellation event
             and closes the approval channel.
        3. Creates a TurnCapabilities object with the cancellation and approval
             capabilities.
        4. Prepares an agent invocation with the turn capabilities, state, and prompt.
        5. Launches the worker with the agent invocation and cancellation request.
        6. Returns a TurnHandle with the poll, cancel, and poll_approval methods.
    Args:
        agent: The agent to run the turn.
        launch_worker: The worker launcher to execute the turn.
        state: The current conversation state.
        prompt: The prompt for the turn.
    Returns:
        Result[TurnHandle, AgentError]: A result containing the TurnHandle on
            success or an AgentError on failure.
    """
    cancellation_event = Event()
    approval_channel: ApprovalChannel = approval.make_approval_channel()

    def request_cancellation() -> None:
        """
        Request cooperative cancellation of the turn. This sets the cancellation
        event and closes the approval channel to prevent further requests.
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

### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.terminal import TurnView, Draft, Size
from braid.conversation import State


### ~~~ TYPE DEFINITIONS ~~~ ###
@dataclass(frozen=True, slots=True)
class ActiveRequest:
    """Identity and model context for one in-progress request.

    Attributes:
        request_id: Identifier unique within this session, used to match replies.
        prepared: Conversation with the submitted user message already appended.
            A successful reply completes this exact state.
    """

    request_id: int
    prepared: State


@dataclass(frozen=True, slots=True)
class Idle:
    """Session phase in which a new turn may be submitted."""


@dataclass(frozen=True, slots=True)
class Busy:
    """Session phase with one active request.

    Editing and scrolling remain available while submission is disabled.

    Attributes:
        active: Identity and model context for the in-progress request.
    """

    active: ActiveRequest


@dataclass(frozen=True, slots=True)
class Stopping:
    """Session phase in which shutdown is in progress."""


# Exactly one phase applies at a time; only Busy carries an active request.
type Phase = Idle | Busy | Stopping


@dataclass(frozen=True, slots=True)
class Session:
    """Immutable state for a single session.

    Pure transitions produce replacement values. The runtime owns threads,
    queues, clients and clocks.

    Attributes:
        session_id: Stable identifier used to route this session's work and views.
        conversation: Committed model context through the last successful turn.
        turns: Submitted turns in display order, including pending and failed ones.
        phase: Current session phase, which determines what actions are allowed.
        next_request_id: The next request_id to assign to a new turn. Increments on each
            submission.
        revision: Increasing view revision within that session, used to identify
            changes rather than measure elapsed time.
        draft: Current editable input and cursor position.
        size: Current terminal size, used to wrap and scroll the draft.
        scroll: Requested transcript offset in wrapped rows from the bottom.
            Zero follows the latest content; positive values show older content.
        notice: Transient help or notification text, or None when absent. Persistent
            request failures remain attached to their corresponding turns.
    """

    session_id: str
    conversation: State
    turns: tuple[TurnView, ...]
    phase: Phase
    next_request_id: int
    revision: int
    draft: Draft
    size: Size
    scroll: int
    notice: str | None

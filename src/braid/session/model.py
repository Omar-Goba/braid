"""Immutable records for the session model.

The interactive REPL currently tracks its phases through functions in
session.repl. It keeps the active turn's controls in a separate TurnHandle.
"""
### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.terminal import TurnView, Draft, Size
from braid.conversation import State


### ~~~ TYPE DEFINITIONS ~~~ ###
@dataclass(frozen=True, slots=True)
class ActiveRequest:
    """Identity and conversation context for one pending request.

    Attributes:
        request_id: Identifier used to match a reply within this session.
        prepared: Conversation including the user prompt for this request.
    """

    request_id: int
    prepared: State


@dataclass(frozen=True, slots=True)
class Idle:
    """Session phase that accepts a new submission."""


@dataclass(frozen=True, slots=True)
class Busy:
    """Session phase with one request in progress.

    Attributes:
        active: Request whose reply the session is awaiting.
    """

    active: ActiveRequest


@dataclass(frozen=True, slots=True)
class Stopping:
    """Session phase for shutdown after submissions stop."""


# Exactly one phase applies at a time; only Busy carries an active request.
type Phase = Idle | Busy | Stopping


@dataclass(frozen=True, slots=True)
class Session:
    """Snapshot of a session's conversation, activity and terminal view.

    The conversation records committed model context. The view can also
    include pending turns and failed requests. The runtime owns live resources
    such as threads, clients and approval channels.

    Attributes:
        session_id: Stable identifier for routing work and views to this session.
        conversation: Model context through the last successful turn.
        turns: Submitted turns in display order, including any pending or failed
            turns.
        phase: Whether the session is idle, busy or stopping.
        next_request_id: Identifier reserved for the next submission.
        revision: Increasing version number for the session view.
        draft: Editable input and cursor position.
        size: Terminal dimensions used for layout.
        scroll: Offset in wrapped rows above the bottom of the transcript.
            Zero follows the latest content.
        notice: Transient help or status text, or None if there is no notice.
            Each turn carries its own failure details.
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

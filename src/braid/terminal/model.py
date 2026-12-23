### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum


### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import Reply
from braid.agent import AgentError
from braid.fp import Result


### ~~~ TYPE DEFINITIONS ~~~ ###
TerminalSize = tuple[int, int]
type InterruptConsumer = Callable[[], bool]


@dataclass(frozen=True, slots=True)
class Buffer:
    """Wrapped conversation and prompt rows.

    Attributes:
        virtual_buffer: Full transcript and prompt with top padding.
        content_buffer: Scrollable banner, messages and status.
        user_prompt_buffer: Fixed prompt rows below the transcript.
    """

    virtual_buffer: list[str]
    content_buffer: list[str]
    user_prompt_buffer: list[str]


@dataclass(frozen=True, slots=True)
class Size:
    """Terminal dimensions measured in character cells.

    Describes an observed size; constructing this value does not query the
    terminal or guarantee that the dimensions are large enough for layout.

    Attributes:
        width: Number of terminal columns, measured in display cells.
        height: Number of terminal rows.
    """

    width: int
    height: int


@dataclass(frozen=True, slots=True)
class Draft:
    """Text being edited before submission.

    Attributes:
        text: Current input line.
        cursor: Character index where the next insertion begins.
    """

    text: str
    cursor: int


class KeyCode(Enum):
    """An action that can be triggered by a single keypress.

    Attributes:
        BACKSPACE: Delete the character before the cursor.
        DELETE: Delete the character after the cursor.
        LEFT: Move the cursor left by one character.
        RIGHT: Move the cursor right by one character.
        HOME: Move the cursor to the beginning of the line.
        END: Move the cursor to the end of the line.
        SUBMIT: Submit the current input for processing.
        END_OF_INPUT: Signal that there is no more input to process.
        QUIT: Exit the application or terminate the session.
    """

    BACKSPACE = "backspace"
    DELETE = "delete"
    LEFT = "left"
    RIGHT = "right"
    HOME = "home"
    END = "end"
    SUBMIT = "submit"
    END_OF_INPUT = "end_of_input"
    QUIT = "quit"


@dataclass(frozen=True, slots=True)
class Insert:
    """An action that inserts text at the current cursor position.

    Attributes:
        text: The text to be inserted.
    """

    text: str


@dataclass(frozen=True, slots=True)
class Scroll:
    """An action that scrolls the transcript by a specified number of rows.

    Attributes:
        row: The number of rows to scroll. Positive values scroll up (toward older content),
            while negative values scroll down (toward newer content).
    """

    row: int


# A decoded key is either a simple action or an action carrying a payload.
type Key = KeyCode | Insert | Scroll


@dataclass(frozen=True, slots=True)
class Decoder:
    """Incomplete terminal input retained between byte reads.

    Contains raw bytes rather than decoded text. The input loop supplies timeout
    information separately; this value does not read a clock or the terminal.

    Attributes:
        pending_utf8: Incomplete UTF-8 character bytes awaiting further input.
            Empty bytes means there is no incomplete character.
        pending_escape: Incomplete terminal escape sequence awaiting further
            input or expiry. Empty bytes means there is no pending sequence.
    """

    pending_utf8: bytes
    pending_escape: bytes


@dataclass(frozen=True, slots=True)
class Throbber:
    """Animation frames and their playback interval.

    File loading and validation belong to the asset loader; this model only
    carries the resulting immutable values.

    Attributes:
        frames: Nonempty sequence of printable animation frames in playback order.
        interval: Positive delay between frames, measured in milliseconds.
    """

    frames: tuple[str, ...]
    interval: int


@dataclass(frozen=True, slots=True)
class TerminalAssets:
    """Loaded presentation assets used by pure terminal layout.

    Holds content rather than filesystem paths. The renderer interprets styling;
    this model performs no file reads or terminal writes.

    Attributes:
        banner: Banner text displayed before the conversation.
        user_marker: Marker preceding user messages and the editable prompt.
            May contain multiple lines and ANSI styling.
        assistant_marker: Marker preceding assistant replies. May contain multiple
            lines and ANSI styling.
        throbber: Frames and timing used to indicate an active request.
    """

    banner: str
    user_marker: str
    assistant_marker: str
    throbber: Throbber


@dataclass(frozen=True, slots=True)
class Pending:
    """Marker for a submitted turn that has no result yet.

    Carries no payload. Replaced by Ok(reply) or Err(error) when the request
    finishes. This presentation state does not extend the generic Result type.
    """

    pass


# A turn is awaiting a result, has a reply, or has a failure.
# Keeping it beside TurnView, not in fp/result.py.
type TurnOutCome = Pending | Result[Reply, AgentError]


@dataclass(frozen=True, slots=True)
class TurnView:
    """Presentation record for one submitted user turn.

    Remains visible if the request fails, independently of whether the turn is
    included in later model context.

    Attributes:
        request_id: Request identifier unique within the owning session.
        prompt: Original user text submitted for this turn.
        outcome: Pending() while awaiting a result, Ok(reply) on success, or
            Err(error) on failure. The failure belongs to this specific turn.
    """

    request_id: int
    prompt: str
    outcome: TurnOutCome


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Immutable session presentation data published to the renderer.

    Describes what to display without terminal I/O, thread handles, or clients.
    The renderer can reuse this value while advancing its local animation clock.

    Attributes:
        session_id: Identity of the session whose view this snapshot describes.
        revision: Increasing view revision within that session, used to identify
            changes rather than measure elapsed time.
        turns: Submitted turns in display order, including pending and failed ones.
        draft: Editable input and cursor position at publication time.
        size: Most recent terminal dimensions known by the session. The renderer
            may observe a newer size before the session receives its resize event.
        scroll: Requested transcript offset in wrapped rows from the bottom.
            Zero follows the latest content; positive values show older content.
        busy: Whether the session has an active request, derived from its phase.
        notice: Transient help or notification text, or None when absent. Persistent
            failures are attached to turns rather than stored only in this field.
    """

    session_id: str
    revision: int
    turns: tuple[TurnView, ...]
    draft: Draft
    size: Size
    scroll: int
    busy: bool
    notice: str | None


@dataclass(frozen=True, slots=True)
class Frame:
    """A fully laid-out terminal screen and its cursor position.

    Produced by pure layout for a particular terminal size. Short transcripts
    are padded above; terminal output only writes these rows and positions the
    cursor. ANSI cursor coordinates are converted to one-based values on output.

    Attributes:
        rows: Exactly one string per terminal row, including padding, activity
            space, and the editable prompt. Strings may contain ANSI styling.
        cursor_row: Zero-based terminal row containing the input cursor.
        cursor_column: Zero-based display-cell column of the input cursor.
        max_scroll: Maximum transcript offset permitted by this layout, in rows.
        effective_scroll: Requested offset clamped between zero and max_scroll
            using this frame's actual terminal dimensions.
    """

    rows: tuple[str, ...]
    cursor_row: int
    cursor_column: int
    max_scroll: int
    effective_scroll: int


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

# Step 1: define the immutable model

Start with the [filesystem](README.md#1-start-with-the-filesystem). This chapter
adds data definitions, not running threads. The first implementation can still use
your current CLI until the final wiring step.

All code blocks in this chapter are typed pseudocode, not implementation code.

## 1. Terminal values: `core/terminal/model.py`

### Model docstring convention

Use Google-style class docstrings: a short summary, any useful explanation, and
an `Attributes:` section for public fields. Describe units, index conventions,
and meaning rather than repeating the type annotation. Marker types with no
fields need only a summary and explanation; do not add empty sections. These
follow the [Google Python class docstring guidance](https://google.github.io/styleguide/pyguide.html#384-classes).

Use `Args:`, `Returns:`, and `Raises:` when relevant to functions or explicit
constructors, not as substitutes for a model's `Attributes:` section. Returning
an `Err` value is not raising an exception. Applying Google-style docstrings does
not change the project's import ordering or other formatting conventions.

The pseudocode below uses the names already chosen in your terminal model:
`Size.width/height`, `Scroll.row`, `KeyCode`, and `TurnOutCome`. It also makes the
agreed outcome representation explicit: `Pending` plus your existing `Result`,
without new `Succeeded` or `Failed` wrappers. Type aliases get an adjacent
explanation; they are not classes with an `Attributes:` section.

```text
# PSEUDOCODE: every record is frozen and slotted in real Python.
# Tuples stay tuples through all nested fields. Frozen + list is not immutable.

record Size:
    """Terminal dimensions measured in character cells.

    Describes an observed size; constructing this value does not query the
    terminal or guarantee that the dimensions are large enough for layout.

    Attributes:
        width: Number of terminal columns, measured in display cells.
        height: Number of terminal rows.
    """

    width: int
    height: int

record Draft:
    """Editable user input and its insertion position.

    Attributes:
        text: Current input, including text typed while a request is running.
        cursor: Zero-based Python string index where insertion occurs. Ranges
            from zero through len(text); not a terminal display-cell column.
    """

    text: str
    cursor: int

enum KeyCode:
    """Input actions that carry no additional data.

    Identifies decoded actions rather than raw terminal byte sequences.

    Attributes:
        BACKSPACE: Delete the character before the cursor.
        DELETE: Delete the character at the cursor.
        LEFT: Move the cursor one string position toward the beginning.
        RIGHT: Move the cursor one string position toward the end.
        HOME: Move the cursor to the beginning of the draft.
        END: Move the cursor to the end of the draft.
        SUBMIT: Request submission of the current draft.
        END_OF_INPUT: Handle Ctrl-D: delete at the cursor when the draft is
            nonempty, or request exit when it is empty.
        QUIT: Request application shutdown.
    """

    BACKSPACE | DELETE | LEFT | RIGHT | HOME | END | SUBMIT | END_OF_INPUT | QUIT

record Insert:
    """A decoded request to insert text into the draft.

    Attributes:
        text: Text to insert at the cursor. May contain multiple characters.
    """

    text: str

record Scroll:
    """A requested change to the transcript scroll offset.

    Attributes:
        row: Number of rows to move. Positive values move toward older content;
            negative values move toward the bottom. This is not a row index.
    """

    row: int

# A decoded key is either a simple action or an action carrying a payload.
type Key = KeyCode | Insert | Scroll

record Decoder:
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

record Throbber:
    """Animation frames and their playback interval.

    File loading and validation belong to the asset loader; this model only
    carries the resulting immutable values.

    Attributes:
        frames: Nonempty sequence of printable animation frames in playback order.
        interval: Positive delay between frames, measured in milliseconds.
    """

    frames: tuple[str, ...]
    interval: int

record TerminalAssets:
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

# MOVE the existing Throbber and TerminalAssets definitions from effects/assets.
# Their loaders stay in effects/assets; startup's Assets can still group them.

record Pending:
    """Marker for a submitted turn that has no result yet.

    Carries no payload. Replaced by Ok(reply) or Err(error) when the request
    finishes. This presentation state does not extend the generic Result type.
    """

# A turn is awaiting a result, has a reply, or has a failure.
# Keep this alias beside Pending and TurnView, not in core/result.py.
type TurnOutCome = Pending | Result[Reply, ChatError]

record TurnView:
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

record Snapshot:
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

record Frame:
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

# Snapshot is presentation data. It does not contain a client, queue, or Thread.
# Frame is already laid out: the output thread does not decide conversation state.
```

Why separate `Snapshot` from `Frame`? The renderer can animate the same snapshot
without asking the coordinator for another state transition. A terminal resize
also needs an immediate frame at the actual dimensions while the resize event is
on its way to the session.

## 2. Session values: `core/session/model.py`

```text
record ActiveRequest:
    request_id: int
    prepared: State           # prepare_turn(committed history, submitted prompt).

variant Phase:
    Idle
    Busy(active: ActiveRequest)
    Stopping

# Busy contains its request. No separate bool + optional request that can disagree.

record Session:
    session_id: str
    conversation: State       # Model context through the last SUCCESSFUL turn.
    turns: tuple[TurnView, ...] # Visible turns, including pending and failed ones.
    phase: Phase
    next_request_id: int      # Monotonic within this session; no clock/UUID here.
    revision: int
    draft: Draft
    size: Size
    scroll: int
    notice: str | None

```

The prepared state lives in `Busy`. A successful reply completes that exact state.
A failure leaves committed model context alone and marks the visible turn failed.
This implements the proposed failed-context policy from the plan's introduction.
Do not turn an error string into an assistant message.

The initial session starts from bootstrap's initial system-prompt `State`.
Restoring arbitrary saved histories is outside this milestone. Keep existing
`State`, `Reply`, `Usage`, `prepare_turn`, and `complete_turn` intact.

## 3. Events and effect descriptions: `core/session/events.py`

```text
variant SessionEvent:
    KeyPressed(key: Key)
    Resized(size: Size)
    ReplyFinished(session_id: str, request_id: int,
                  outcome: Result[Reply, ChatError])
    StopRequested

variant SessionEffect:
    RequestReply(session_id: str, request_id: int, prepared: State)
    PublishView(snapshot: Snapshot)
    RequestApplicationQuit

record Transition:
    session: Session
    effects: tuple[SessionEffect, ...]

# Events report something that happened. Effects describe work to perform.
# RequestReply contains data, NOT a function closure that captures mutable state.
# ReplyFinished contains Reply, NOT a new State calculated by the worker.
# Only the coordinator commits conversation transitions.
```

Use direct imports between model and protocol with care. `Transition` lives in
`events.py` alongside `SessionEffect`, keeping imports one-way:
`events -> session model -> terminal model`. Do not make model and events import
each other at runtime merely for annotations.

## 4. Runtime values: effects only

These resources are deliberately mutable. FP isolates that mutation rather than
pretending queues and thread lifetimes are pure values.

```text
# effects/runtime/channels.py
record StopSignal:             # Mutable resource: deliberately NOT a core value.
    event: Event
    lock: Lock
    deadline: float | None     # Published shutdown deadline, monotonic seconds.

record LatestView:
    condition: Condition
    snapshot: Snapshot | None # One replaceable slot, protected by the condition.
    closed: bool

# effects/runtime/session.py
record SessionHandle:
    session_id: str
    inbox: Queue[SessionEvent]
    stop: StopSignal          # Out-of-band stop; cannot be stuck behind typing.
    coordinator: Thread
    # Coordinator-local resources, NOT fields in immutable Session:
    # active worker handle, cancellation Event, client, next immutable Session.

# effects/runtime/supervisor.py
variant SupervisorEvent:
    InputKey(key: Key)
    SizeChanged(size: Size)
    QuitRequested
    InputClosed

variant WorkerReport:
    Exited(owner: str, outcome: Result[None, ExecutionError | TerminalError])

record Runtime:
    supervisor_inbox: Queue[SupervisorEvent]
    reports: SimpleQueue[WorkerReport]
    views: LatestView
    session: SessionHandle     # One registered/selected session in this version.
    input_stop: StopSignal
    renderer_stop: StopSignal
    input_thread: Thread
    renderer_thread: Thread

# Never put SessionHandle or Runtime in a snapshot or a session event.
# The supervisor manages handles; it does not inspect/mutate coordinator locals.
```

`WorkerReport` travels through a separate low-volume report channel. If a normal
inbox fills, its producer can report delivery failure without trying to report the
failure into that same full inbox. Only the supervisor consumes these reports.

Add `ExecutionError` and `ExecutionErrorKind` to existing `core/errors.py`:
`THREAD_START`, `THREAD_FAILURE`, `DELIVERY_FAILURE`, `SHUTDOWN_TIMEOUT`.
Do not name your type `RuntimeError`, which would shadow Python's exception type.
Keep API/model failures as `ChatError`; terminal failures as `TerminalError`.

```text
def create_execution_error(
    kind: ExecutionErrorKind,
    message: str,
) -> Err[ExecutionError]:
    # PURE: match your existing smart constructor notation.
    # Return data describing the failure; do not raise it or print it.
    return Err(ExecutionError(kind, message))
```

## Checkpoint

You should now be able to draw a pending turn on paper and identify its owner,
request, model input, visible text, and eventual result. No new thread starts yet.
Next: [pure functions](02-pure-functions.md).

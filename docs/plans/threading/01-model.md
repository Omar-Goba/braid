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
    """Identity and prepared model context for one in-progress request.

    Attributes:
        request_id: Identifier unique within this session, used to match replies.
        prepared: Conversation with the submitted user message already appended.
            A successful reply completes this exact state.
    """

    request_id: int
    prepared: State

record Idle:
    """Session phase in which a new turn may be submitted.

    Carries no payload because there is no active request to identify.
    """

record Busy:
    """Session phase with one active request.

    Editing and scrolling remain available; submitting another turn is deferred.

    Attributes:
        active: Request identity and prepared conversation awaiting completion.
    """

    active: ActiveRequest

record Stopping:
    """Session phase that accepts no new work or conversation completions.

    Describes the pure lifecycle decision. Runtime resources perform cancellation
    and cleanup; constructing this marker does not stop any thread.
    """

# Exactly one phase applies at a time; only Busy carries an active request.
type Phase = Idle | Busy | Stopping

# Busy contains its request. No separate bool + optional request that can disagree.

record Session:
    """Immutable authoritative state owned by one session coordinator.

    Pure transitions produce replacement values. Threads, queues, clients, and
    clocks belong to the runtime rather than this model.

    Attributes:
        session_id: Stable identity used to route this session's work and views.
        conversation: Committed model context through the last successful turn.
            Failed turns remain visible separately under the proposed policy.
        turns: Submitted turns in display order, including pending and failed ones.
        phase: Current lifecycle phase; Busy contains its active request.
        next_request_id: Next identifier to allocate, increasing within the session.
        revision: Increasing presentation revision, not a timestamp.
        draft: Current editable input and string-index cursor position.
        size: Most recent terminal dimensions delivered to the coordinator.
        scroll: Transcript offset in wrapped rows from the bottom. Zero shows the
            latest content; layout clamps positive offsets to available history.
        notice: Transient help or notification text, or None when absent. Persistent
            request failures remain attached to their corresponding turns.
    """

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
record KeyPressed:
    """Decoded input delivered to the selected session.

    Attributes:
        key: Editing, scrolling, submission, or exit action to interpret.
    """

    key: Key

record Resized:
    """Observed terminal dimensions delivered to a session.

    Attributes:
        size: Newly observed size, which may temporarily be too small for layout.
    """

    size: Size

record ReplyFinished:
    """Completion of a particular session request, including failure to start.

    The coordinator checks both identities before applying the result. Receiving
    this event does not itself imply that the reply is current or successful.

    Attributes:
        session_id: Identity of the session that owns the request.
        request_id: Identifier of the request that produced this completion.
        outcome: Ok(reply) on success or Err(error) on failure. Pending is not
            valid here because this event reports a completed outcome.
    """

    session_id: str
    request_id: int
    outcome: Result[Reply, ChatError]

record StopRequested:
    """Request for a session to enter its stopping phase.

    Carries no payload. The runtime supplies shutdown deadlines separately from
    pure state; this event does not perform thread cancellation.
    """

# Events contain immutable descriptions of things that happened.
type SessionEvent = KeyPressed | Resized | ReplyFinished | StopRequested

record RequestReply:
    """Description of model work for the session runtime to start.

    Attributes:
        session_id: Identity of the session that owns the work.
        request_id: Identifier to attach to its eventual completion.
        prepared: Immutable model input with the user prompt already appended.
            The worker must not prepare the same turn again.
    """

    session_id: str
    request_id: int
    prepared: State

record PublishView:
    """Description of a presentation update for the runtime to publish.

    Attributes:
        snapshot: Immutable view to offer to the renderer's latest-view channel.
    """

    snapshot: Snapshot

record RequestApplicationQuit:
    """Description of an application shutdown request for the supervisor.

    Carries no payload and performs no cleanup itself.
    """

# Effects are data describing work, not callbacks that execute it.
type SessionEffect = RequestReply | PublishView | RequestApplicationQuit

record Transition:
    """Result of applying one event to an immutable session.

    Attributes:
        session: Next authoritative value, installed before effects are executed.
        effects: Ordered immutable descriptions for the runtime to interpret.
            An empty tuple means no external work was requested.
    """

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
record RuntimeSettings:
    """Timing and capacity settings for effectful execution.

    Immutable configuration values; unlike the handles below, this record does
    not contain live resources. Provider timeout settings remain with the client.

    Attributes:
        inbox_capacity: Positive maximum number of events in each reliable inbox.
        send_timeout: Maximum wait for accepting one event, in seconds.
        poll_timeout: Maximum routine stop-observation wait, in seconds.
        renderer_startup_timeout: Maximum wait for renderer readiness, in seconds.
        grace: Maximum cleanup period after shutdown begins, in seconds. Shared
            absolute deadlines prevent each join from receiving a fresh period.
    """

    inbox_capacity: int
    send_timeout: float
    poll_timeout: float
    renderer_startup_timeout: float
    grace: float

record StopSignal:             # Mutable resource: deliberately NOT a core value.
    """Out-of-band stop request and its shared cleanup deadline.

    Runtime helpers synchronize access; this resource is never sent as session
    state or presentation data.

    Attributes:
        event: Thread-safe signal allowing loops to observe stop without reading
            a potentially full inbox.
        lock: Lock protecting deadline reads and updates.
        deadline: Absolute monotonic-clock time by which cleanup should finish,
            or None before a deadline is established. Later requests may shorten it.
    """

    event: Event
    lock: Lock
    deadline: float | None     # Published shutdown deadline, monotonic seconds.

record LatestView:
    """Synchronized single slot for the latest undrawn snapshot.

    A newer snapshot may replace an older undrawn one. This policy applies to
    presentation only, never to keystrokes or request completions.

    Attributes:
        condition: Synchronization primitive protecting the slot and closed flag,
            and waking the renderer on publication or closure.
        snapshot: Most recent offered snapshot, or None when the slot is empty.
            The renderer retains its last consumed snapshot separately.
        closed: Whether publication has stopped and waiters should be awakened.
    """

    condition: Condition
    snapshot: Snapshot | None # One replaceable slot, protected by the condition.
    closed: bool

# effects/runtime/session.py
record SessionHandle:
    """Supervisor-facing resources for one running session.

    Exposes routing and lifecycle controls, not the coordinator's local state.

    Attributes:
        session_id: Stable identity of the session represented by this handle.
        inbox: Reliable event channel consumed by that session's coordinator.
        stop: Out-of-band shutdown signal and cleanup deadline.
        coordinator: Thread executing the session's event loop. Request worker
            handles remain owned and tracked inside that loop.
    """

    session_id: str
    inbox: Queue[SessionEvent]
    stop: StopSignal          # Out-of-band stop; cannot be stuck behind typing.
    coordinator: Thread
    # Coordinator-local resources, NOT fields in immutable Session:
    # active worker handle, cancellation Event, client, next immutable Session.

# effects/runtime/supervisor.py
record InputKey:
    """Decoded keyboard action awaiting supervisor routing.

    Attributes:
        key: Action to route to the selected session, unless it requests global quit.
    """

    key: Key

record SizeChanged:
    """Terminal-size observation awaiting supervisor routing.

    Attributes:
        size: Dimensions observed by the renderer and destined for the session.
    """

    size: Size

record QuitRequested:
    """Request for the supervisor to begin application shutdown.

    Carries no payload. Cleanup is coordinated by the supervisor, not the sender.
    """

record InputClosed:
    """Notification that the input stream reached end-of-file.

    Carries no payload and requests normal application shutdown. Unlike Ctrl-D's
    decoded action, an actual stream closure is not conditional on draft contents.
    """

type SupervisorEvent = InputKey | SizeChanged | QuitRequested | InputClosed

record Exited:
    """Final lifecycle report from one guarded thread operation.

    This is separate from ReplyFinished: a successfully delivered model Err can
    still mean the request worker itself completed its job successfully.

    Attributes:
        owner: Unique runtime label identifying the reporting component or worker.
        outcome: Ok(None) after successful execution and cleanup, or Err(error)
            for execution or terminal failure. None is a unit payload here, not
            an indication of a pending request.
    """

    owner: str
    outcome: Result[None, ExecutionError | TerminalError]

# One report variant is sufficient for the current milestone.
type WorkerReport = Exited

record Runtime:
    """Application resources registered for routing and coordinated cleanup.

    Owned by the supervisor. Contains live handles rather than pure session data;
    owning these resources does not permit mutating a coordinator's local state.

    Attributes:
        supervisor_inbox: Reliable channel for routed input and lifecycle requests.
        reports: Separate low-volume channel for final thread reports, allowing
            failures to surface even when a normal inbox is full.
        views: Latest-snapshot slot shared by the session publisher and renderer.
        session: Handle for the sole selected session in this milestone.
        input_stop: Shutdown control for the keyboard reader.
        renderer_stop: Shutdown control for terminal output.
        input_thread: Registered keyboard-reading thread.
        renderer_thread: Registered terminal-output thread.
    """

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
enum ExecutionErrorKind:
    """Categories of runtime scheduling, delivery, and cleanup failure.

    Attributes:
        THREAD_START: A runtime thread could not be constructed or started.
        THREAD_FAILURE: A thread operation or resource cleanup failed unexpectedly.
        DELIVERY_FAILURE: An event could not be accepted within its send deadline.
        SHUTDOWN_TIMEOUT: Owned work did not exit within the cleanup deadline.
    """

    THREAD_START | THREAD_FAILURE | DELIVERY_FAILURE | SHUTDOWN_TIMEOUT

record ExecutionError:
    """Immutable description of a runtime execution failure.

    Returned as an Err payload rather than raised as a Python exception.

    Attributes:
        kind: Category used to distinguish runtime failure behavior.
        message: Human-readable explanation without credentials or other secrets.
    """

    kind: ExecutionErrorKind
    message: str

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

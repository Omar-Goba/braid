# Step 1: define the immutable model

Start with the [filesystem](README.md#1-start-with-the-filesystem). This chapter
adds data definitions, not running threads. The first implementation can still use
your current CLI until the final wiring step.

All code blocks in this chapter are typed pseudocode, not implementation code.

## 1. Terminal values: `core/terminal/model.py`

```text
# PSEUDOCODE: every record is frozen and slotted in real Python.
# Tuples stay tuples through all nested fields. Frozen + list is not immutable.

record Size:
    columns: int
    rows: int

record Draft:
    text: str
    cursor: int                 # Python string index, NOT terminal cell column.

variant Key:
    Insert(text: str)
    Backspace | Delete | Left | Right | Home | End
    Scroll(rows: int)          # Positive moves up; negative moves toward bottom.
    Submit
    EndOfInput                # Ctrl-D: delete here, quit only if draft is empty.
    Quit                      # Ctrl-C.

record Decoder:
    pending_utf8: bytes       # A read can end halfway through a UTF-8 character.
    pending_escape: bytes     # A key's escape sequence can span multiple reads.

record Throbber:
    frames: tuple[str, ...]
    interval: int             # Existing asset uses milliseconds; retain this.

record TerminalAssets:
    banner: str
    user_marker: str
    assistant_marker: str
    throbber: Throbber

# MOVE the existing Throbber and TerminalAssets definitions from effects/assets.
# Their loaders stay in effects/assets; startup's Assets can still group them.

record TurnView:
    request_id: int
    prompt: str
    outcome: Pending | Succeeded(reply: Reply) | Failed(error: ChatError)

record Snapshot:
    session_id: str
    revision: int             # Increases on each accepted visible change.
    turns: tuple[TurnView, ...]
    draft: Draft
    size: Size                # Most recent size known by this session.
    scroll: int
    busy: bool
    notice: str | None        # Help or transient notification; not failed history.

record Frame:
    rows: tuple[str, ...]      # Exactly height rows, padding ABOVE short content.
    cursor_row: int           # Zero-based; output converts to ANSI's one-based.
    cursor_column: int
    max_scroll: int
    effective_scroll: int     # Always clamped against THIS layout's dimensions.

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

# Step 3: execute the decisions

Here the mutation is intentional: local runtime variables, queues, locks, terminal
settings, and threads. Keep it here. This chapter's loops are effectful interpreters
of the pure values from step 2.

All code blocks in this chapter are typed pseudocode, not implementation code.

## 1. Channels: `effects/runtime/channels.py`

Use two delivery policies, because keys/results and screen snapshots have
different meanings. Dropping a keystroke changes input; dropping a superseded
screen snapshot simply avoids drawing an obsolete frame.

| Channel | Policy |
| --- | --- |
| Supervisor inbox | Bounded reliable FIFO, e.g. 512 entries; finite send timeout |
| Session inbox | Bounded reliable FIFO, e.g. 512 entries; finite send timeout |
| Renderer view | One latest snapshot slot; replace older undrawn snapshot |
| Thread reports | Separate `SimpleQueue`, one terminal report per thread; no high-frequency updates |
| Stop signals | `StopSignal`s outside inboxes; shutdown must not wait behind a full FIFO |

These capacities/timeouts are named runtime settings, not core constants. FIFO
means arrival order, not a guarantee about which of two concurrent producers wins.
Never hold a channel lock while doing model, rendering, or other external work.

```text
def send_event[T](
    inbox: Queue[T], event: T, timeout_seconds: float,
) -> Result[None, ExecutionError]:
    # EFFECT: bounded put. Successful means accepted into the inbox, not processed.
    # Queue.Full -> DELIVERY_FAILURE Err. Do not silently drop keys or completions.
    # Caller reports failure through the separate report channel and stops that
    # producer. Supervisor treats failed delivery as fatal for this milestone.
    return accepted_or_error


def publish_view(channel: LatestView, snapshot: Snapshot) -> None:
    # EFFECT: acquire condition, replace slot, notify renderer, release condition.
    # Ignore publication after close. There is one session producer for now.
    # No Queue.empty/get/put sequence: that replacement race is why this is a slot.
    # Session revision lets renderer identify whether the view actually changed.
    # No terminal writes or layout calculations while holding this lock.


def wait_for_view(
    channel: LatestView, timeout_seconds: float,
) -> Snapshot | None:
    # EFFECT: condition wait until a slot exists, channel closes, or timeout.
    # Atomically take the slot and clear it; return immutable snapshot or None.
    # Renderer retains its last snapshot locally for animation between updates.
    # A close notifies the condition so shutdown need not wait for a full timeout.
    return snapshot_or_none


def close_views(channel: LatestView) -> None:
    # EFFECT: under condition lock, mark closed and notify all waiters.
    # Idempotent. Do not close the terminal or join a thread while holding the lock.


def request_stop(signal: StopSignal, deadline: float) -> None:
    # EFFECT: under lock, keep the earlier of old/new deadline, then set event.
    # Repeated stop requests can shorten shutdown, never extend it.
    # Supervisor calls this for input, renderer, and coordinator stop signals.


def cleanup_deadline(signal: StopSignal, fallback_grace: float) -> float:
    # EFFECT: under lock, read the published deadline.
    # If this loop failed before supervisor requested stop, establish its local
    # monotonic-now + fallback grace deadline; supervisor may later shorten it.
    # Cleanup rechecks the shared deadline between bounded join slices.
    return deadline
```

## 2. Thread boundary: `effects/runtime/channels.py`

Keep the launcher in shared runtime plumbing so session and terminal modules do
not need to import their supervisor. That avoids a circular dependency.

```text
def launch_thread(
    owner: str,
    operation: Callable[[], Result[None, ExecutionError | TerminalError]],
    reports: SimpleQueue[WorkerReport],
    *, daemon: bool = False,
) -> Result[Thread, ExecutionError]:
    # EFFECT: construct and start a named Thread running guarded_operation below.
    # Thread construction/start errors -> THREAD_START Err; no success handle.
    # This helper knows nothing about session states or provider responses.
    # Main supervisor calls it for input/output/coordinator; coordinator calls it
    # for its own request worker. The session therefore owns its worker handles.
    return thread_or_error


def guarded_operation(
    owner: str,
    operation: Callable[[], Result[None, ExecutionError | TerminalError]],
    reports: SimpleQueue[WorkerReport],
) -> None:
    # EFFECT: invoke operation; report its returned Result exactly once.
    # Catch unexpected Exception at THIS outer boundary and convert to THREAD_FAILURE.
    # Also account for unexpected SystemExit/other BaseException exits here so a
    # worker cannot disappear without a lifecycle report. No application logic
    # below this boundary should intentionally raise SystemExit.
    # Put Exited(owner, outcome) on the report channel in the final path.
    # Never print a traceback into the alternate screen.
```

`launch_thread` wraps the operation with `guarded_operation`; do not implement
thread subclass hierarchies. Partial application here is resource wiring, not
currying imposed on your pure result pipeline.

## 3. Input thread: `effects/terminal/input.py`

```text
def run_input(
    supervisor_inbox: Queue[SupervisorEvent],
    stop: StopSignal,
    send_timeout: float,
) -> Result[None, TerminalError | ExecutionError]:
    # EFFECT: this loop owns keyboard reads, NOT text/draft editing.
    # Validate stdin.isatty(); save original termios BEFORE making changes.
    # Enter cbreak mode; preserve Enter as CR by clearing ICRNL, as current code does.
    # Keep ISIG behavior explicit: main receives SIGINT and requests shutdown.
    # Use select with a short bounded timeout, e.g. <= 50ms, to observe stop.event.
    # On bytes: decode_keys(local_decoder, bytes, escape_expired=False).
    # On an incomplete escape timeout: decode_keys(..., b"", escape_expired=True).
    # Use a monotonic deadline for that timeout, not sleeps inside the decoder.
    # Send each key as InputKey through send_event. Delivery Err ends this loop.
    # EOF -> InputClosed; stop -> return Ok(None).
    # Never invoke redraw, never call print/stdout, never mutate a Session.
    # In finally: restore original termios even if reading/decoding/delivery fails.
    # Convert I/O and restore errors to TerminalError; preserve cleanup failures
    # along with the original failure message if both happen.
    return input_and_cleanup_outcome
```

The renderer, not input, observes terminal size. That keeps animation and resize
progressing even while there are no keystrokes.

## 4. Output thread: `effects/terminal/output.py`

Move existing `terminal_io`, `use_alternate_screen`, `restore_normal_screen`, and
`get_terminal_size` here. The first three preserve their Result behavior and
cleanup semantics; `get_terminal_size` returns the new `Size` value.

```text
def terminal_io[**P, T](
    operation: Callable[P, T],
) -> Callable[P, Result[T, TerminalError]]:
    # Existing decorator: catch terminal I/O exceptions and return your Err.
    # Preserve function metadata; no new scheduling or broad error suppression.
    return wrapped_operation

def use_alternate_screen() -> Result[None, TerminalError]:
    # EFFECT: existing ANSI entry behavior; called only by the output thread.
    return entry_outcome

def restore_normal_screen() -> Result[None, TerminalError]:
    # EFFECT: reset SGR, restore cursor visibility, and leave alternate screen.
    # Must run even if first frame/layout fails after entering the screen.
    return restoration_outcome

def get_terminal_size() -> Result[Size, TerminalError]:
    # EFFECT: read OS dimensions; do not assume initial size remains correct.
    # Nonpositive/tiny sizes are handled as temporarily invalid layout.
    return size_or_io_error


def draw_frame(frame: Frame) -> Result[None, TerminalError]:
    # EFFECT: only this output thread writes to stdout during terminal operation.
    # Frame already contains rows, padding, input viewport, and cursor position.
    # Move to each row, clear it, write row; position cursor last; flush once.
    # ANSI coordinates = frame zero-based coordinates + 1.
    # Keep bottom-right protection from existing code.
    # Start with full redraw; differential drawing is a later optimization.
    # No reading keys, fetching model replies, or mutating Session here.
    return write_outcome


def run_renderer(
    views: LatestView,
    assets: TerminalAssets,
    supervisor_inbox: Queue[SupervisorEvent],
    stop: StopSignal,
    ready: Event,
    send_timeout: float,
) -> Result[None, TerminalError | ExecutionError]:
    # EFFECT: enter alternate screen; only after successful entry set ready.
    # Keep snapshot, last_size, animation_index, and next_tick LOCAL to this loop.
    # Wait for latest view until the earlier of animation tick or resize poll.
    # Limit waiting to a short stop-observation interval (e.g. <= 50ms).
    # Always release the channel lock before layout or terminal I/O.
    # On a new busy request/revision: keep an explicit request/phase comparison
    # so ordinary typing does not restart the throbber on every key.
    # Detect Idle->Busy to reset animation; ticks use monotonic time.
    # On size change: send SizeChanged, and draw immediately at actual size.
    # build_frame(last_snapshot, assets, actual_size, index) handles its own clamp.
    # INVALID_SIZE: skip drawing, keep polling; other layout/I/O Err ends the loop.
    # Draw on view change, size change, or busy tick. Idle means no busy polling
    # redraws; waiting for resize/stop still uses a bounded interval.
    # If stop.event is set, exit promptly rather than draining old snapshots.
    # In finally: restore normal screen. Return restore failure if it occurs,
    # combining its message with any original error rather than hiding either.
    return rendering_and_cleanup_outcome
```

Initialize `ready` in the supervisor before launch. A startup timeout or an error
report before `ready` is set is a failed renderer startup, not a successful screen.

## 5. Request adapter: `effects/llm.py`

Keep response interpretation and provider I/O here. Remove `_run_request` and
`start_request` only after the runtime replacement is wired and verified.

```text
def interpret_response(response: Response) -> Result[Reply, ChatError]:
    # Existing extraction/validation of status, output_text, and usage.
    # Expected malformed response -> INVALID_RESPONSE Err; no terminal writes.
    return reply_or_error

def request_reply(
    prepared: State,
    client: OpenAI,
) -> Result[Reply, ChatError]:
    # EFFECT: existing provider call and interpret_response pipeline.
    # prepared already includes the user prompt; never call prepare_turn here.
    # Use the client's explicitly configured finite request timeout/retry policy.
    # API exception -> ChatError Err, preserving useful classification.
    # No Thread, Queue, UI state, or complete_turn here.
    return reply_or_error
```

Your existing `call_llm` combines prepare/request/complete. It is superseded in
the interactive path because the coordinator now owns those pure transitions.
Remove it once no callers remain, or retain it only for a deliberate synchronous
consumer; do not have workers call it and return competing `State` objects.

## 6. Session runtime: `effects/runtime/session.py`

```text
def run_request(
    command: RequestReply,
    client: OpenAI,
    inbox: Queue[SessionEvent],
    cancel: Event,
    send_timeout: float,
) -> Result[None, ExecutionError]:
    # EFFECT: one model invocation for this session-owned worker.
    # If cancellation is already set, return Ok without making the call.
    # Call request_reply(command.prepared, client).
    # Convert unexpected provider-wrapper exceptions into UNEXPECTED_FAILURE Err
    # so Busy cannot remain forever after an ordinary worker failure.
    # If cancellation was set while blocked, discard result; session is stopping.
    # Otherwise send ReplyFinished(session_id, request_id, outcome) to OWN inbox.
    # Delivery failure returns ExecutionError; launcher reports it to supervisor.
    # Ok means result was delivered, NOT that the model call itself succeeded.
    return delivery_outcome


def start_session(
    initial: Session,
    client: OpenAI,
    assets: TerminalAssets,
    views: LatestView,
    supervisor_inbox: Queue[SupervisorEvent],
    reports: SimpleQueue[WorkerReport],
    settings: RuntimeSettings,
) -> Result[SessionHandle, ExecutionError]:
    # EFFECT: allocate this session's inbox and StopSignal; launch coordinator.
    # Pass immutable initial data and session-owned external resources explicitly.
    # Return named handle, not (thread, queue, stop, ...) at every call site.
    # Allocation/start failure -> Err, clean anything already allocated.
    # On success, client ownership transfers to this session runtime.
    return handle_or_error


def run_session(
    initial: Session,
    client: OpenAI,
    assets: TerminalAssets,
    inbox: Queue[SessionEvent],
    stop: StopSignal,
    views: LatestView,
    supervisor_inbox: Queue[SupervisorEvent],
    reports: SimpleQueue[WorkerReport],
    settings: RuntimeSettings,
) -> Result[None, ExecutionError]:
    # EFFECT: the ONLY loop that replaces this session's authoritative value.
    current = initial
    worker_handles = local_collection()
    cancel = Event()
    publish_view(views, make_snapshot(current))

    # Queue.get timeout stays short so out-of-band stop wins over a full inbox.
    # If stop.event is set, synthesize StopRequested instead of another key.
    # Otherwise receive an event. Timeout alone does not change session state.
    # Compute transition = update_session(current, event, assets).
    # Assign current = transition.session BEFORE interpreting its effects.
    # Interpret the finite effect tuple in order:
    #   PublishView -> publish_view(...).
    #   RequestApplicationQuit -> send QuitRequested to supervisor.
    #   RequestReply -> launch a session-owned run_request worker (daemon=True).
    #     On launch failure, synthesize matching ReplyFinished(Err(ChatError(...)))
    #     for the NEXT transition locally; do not block putting into your own inbox.
    #     Launch is nonblocking: never wait here for a reply, future, or child.
    # Track worker handles; reap already exited workers without blocking.
    # The pure Busy rule prevents another model invocation from being launched.
    # Once Stopping: cancel.set(), stop new effects, finish local cleanup.
    # In finally: always set cancellation, including unexpected coordinator exits.
    # Join owned workers only against cleanup_deadline(stop, settings.grace).
    # Use short join slices and recheck deadline, so supervisor can shorten it.
    # Close client only after workers using it have exited; never race client.close
    # against an active HTTP request. Convert close failures to ExecutionError.
    # If a worker exceeds deadline, report SHUTDOWN_TIMEOUT and leave its resources
    # to process teardown; do not claim transport cancellation has succeeded.
    return session_cleanup_outcome
```

The long argument lists above show every dependency for learning. A named
effect-layer `SessionResources` record can group stable resources when you wire
them; do not put those resources into the pure `Session` just to shorten calls.
`RuntimeSettings` is an effect-layer immutable record containing inbox capacity,
send/poll timeouts, renderer startup timeout, and shutdown grace period. Pass
cleanup deadlines as values when coordinating shutdown, not a fresh grace period
for every join.

## Shutdown truth, including the awkward part

Input, renderer, and coordinator are non-daemon threads with cooperative stop
checks. Request workers are tracked daemon threads **as a last-resort exit policy**,
not as a substitute for normal cleanup. Configure finite SDK timeouts and disable
automatic retries initially; an HTTP phase timeout alone is not a hard total
wall-clock guarantee.

If a request ignores cancellation/timeouts, bounded joins cannot kill it. Report
that failure and permit process exit without waiting for its daemon thread. Any
in-flight request can finish remotely; cancellation does not undo remote work.
This is the chosen milestone compromise for bounded exit. Hard isolation/forced
termination would require a different boundary, such as a process.

Unexpected coordinator death must reach the supervisor through `guarded_operation`;
it must not leave an orphan worker and a permanently busy terminal unnoticed.

Next: [wiring and verification](04-wiring-and-checks.md).

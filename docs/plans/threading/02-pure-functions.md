# Step 2: decisions without threads

Implement these before changing the live loop. None of these functions reads a
clock, terminal, environment variable, or queue. Every input needed for a decision
must be an argument. Local loops and temporary lists are fine; do not mutate
anything supplied by the caller or return a shared mutable collection.

All code blocks in this chapter are typed pseudocode, not implementation code.

## 1. Decode input: `core/terminal/input.py`

```text
def decode_keys(
    decoder: Decoder,
    data: bytes,
    *,
    escape_expired: bool,
) -> tuple[Decoder, tuple[Key, ...]]:
    # PURE: byte boundaries are unrelated to character or key boundaries.
    # Combine new bytes with pending decoder bytes before interpreting them.
    # Carry incomplete UTF-8 and incomplete escape sequences into the new Decoder.
    # A completed UTF-8 character becomes Insert(text), if printable.
    # Map Enter (CR) -> Submit; Ctrl-J (LF) -> Scroll(-1); Ctrl-K -> Scroll(+1).
    # Preserve current arrows/PageUp/PageDown/Home/End/delete/backspace bindings.
    # Ctrl-A/E -> Home/End; Ctrl-D -> EndOfInput; Ctrl-C -> Quit if read as bytes.
    # The main-thread SIGINT path handles Ctrl-C when terminal ISIG remains enabled.
    # Consume unsupported escape sequences as units; do not insert their tails.
    # Bound incomplete escape storage; flush/ignore it when escape_expired is true.
    # The I/O loop decides timeout expiry. This function never reads a clock.
    return updated_decoder, decoded_keys_as_tuple


def edit_draft(draft: Draft, key: Key) -> Draft:
    # PURE: construct new text; never mutate an editor shared with another thread.
    # Insert splices at cursor; backspace removes before it; delete removes at it.
    # Left/right clamp to [0, len(text)]; Home/End choose endpoints.
    # EndOfInput deletes at cursor if text is nonempty; empty-draft quit is handled
    # by the session transition, not hidden inside this editor.
    # Submit/scroll/quit do not edit text here.
    # Cursor uses string indices. Display cells are calculated by layout later.
    return Draft(new_text, new_cursor)
```

Move the editing behavior out of `_read_input`; do not create a second editor
implementation with subtly different bindings. Keep the existing code-point
cursor behavior for now; full Unicode grapheme editing is a separate feature.

## 2. Extract layout: `core/terminal/render.py`

Preserve the current ANSI SGR handling, wrapping, multi-line markers, bottom input,
and padding above short transcripts. Change where the functions live before
changing their behavior. Move the associated ANSI regex/constants here too.

Retained helpers, with their intended contracts:

```text
def character_width(char: str) -> int:
    # Existing calculation: combining/format -> 0, wide -> 2, otherwise -> 1.
    # Keep the current limitations rather than introducing a Unicode rewrite.
    return cell_count

def display_width(text: str) -> int:
    # Strip ANSI controls for measurement; sum visible character widths.
    return visible_cell_count

def _wrap_text(text: str, width: int) -> tuple[str, ...]:
    # Internal precondition: width > 0, checked by the public boundary.
    # Keep existing wrapping, newlines, SGR carry-over, reset, control filtering.
    # Temporary lists are fine; freeze the returned rows into a tuple.
    return wrapped_rows

def wrap_text(text: str, width: int) -> Result[tuple[str, ...], TerminalError]:
    # Validate width; return your INVALID_SIZE Err rather than raise ValueError.
    # Otherwise return Ok(_wrap_text(text, width)).
    return wrapped_rows_or_error

def _build_prompt_buffer(marker: str, width: int) -> tuple[str, ...]:
    # Existing internal prompt wrapping; reserve a cursor cell after a full row.
    return marker_rows

def build_prompt_buffer(
    marker: str, width: int,
) -> Result[tuple[str, ...], TerminalError]:
    # Existing validation boundary: width must leave usable room for input.
    return marker_rows_or_error


def build_frame(
    snapshot: Snapshot,
    assets: TerminalAssets,
    size: Size,
    animation_index: int,
) -> Result[Frame, TerminalError]:
    # PURE: size is explicit. Never call get_terminal_size() here.
    # 1. Wrap banner, then each TurnView in order.
    #    Pending() shows the submitted user prompt.
    #    Ok(reply) also shows the assistant Reply.text.
    #    Err(error) also shows an explicit error associated with that turn.
    # 2. Wrap the user marker separately. Preserve its multiple lines.
    # 3. Reserve one fixed activity/notice row ABOVE the fixed prompt.
    #    Busy selects assets.throbber.frames[index % frame_count].
    #    Idle shows the notice or a blank row. Spinner timing never enters Session.
    #    Reserving this row keeps animation from changing transcript scroll range.
    # 4. Horizontally window the draft's last input row around the cursor, using
    #    display widths, as current draw_input does. Move that calculation here.
    # 5. Transcript space = height - prompt rows - activity row.
    #    max_scroll = max(0, transcript rows - available transcript space).
    #    Clamp snapshot.scroll; select transcript rows from the bottom.
    #    Pad ABOVE a transcript shorter than its viewport.
    # 6. Return EXACTLY height rows and a cursor within their bounds.
    #    Final row must not write into the bottom-right terminal cell.
    # 7. Invalid size -> Err. Keep this total for nonpositive/tiny sizes.
    #    The caller decides whether this is a temporary resize condition.
    return Ok(Frame(rows, cursor_row, cursor_column, max_scroll, offset))
```

This replaces pure portions of `build_buffer`, `draw_buffer`, and `draw_input`.
It removes the need for a renderer callback returning maximum scroll to an input
loop: layout is now available directly to the pure session transition.

For invalid tiny dimensions, the renderer temporarily skips drawing and keeps
checking for resize. The session retains draft/history/scroll until layout becomes
valid again. An `INVALID_SIZE` value is not a reason to kill a healthy session.

## 3. Initialize and publish: `core/session/update.py`

```text
def init_session(session_id: str, conversation: State, size: Size) -> Session:
    # PURE: identities and initial size are supplied by startup/runtime.
    # Bootstrap supplies a system-prompt-only State for this milestone.
    # Start Idle, empty turn tuple and draft, cursor/scroll/revision zero,
    # next_request_id = 1, and no notice.
    return initial_session


def make_snapshot(session: Session) -> Snapshot:
    # PURE projection: copy only immutable data needed to present this session.
    # Derive busy from Phase; never maintain a second independent busy flag.
    # Do not export prepared State, model client, mailbox, or thread handles.
    return Snapshot(...)


def publish_change(
    previous: Session,
    candidate: Session,
    effects: tuple[SessionEffect, ...],
    assets: TerminalAssets,
) -> Transition:
    # PURE shared finishing step; keeps update_session readable.
    # If candidate == previous and effects are empty, return a no-op transition.
    # Otherwise run build_frame(make_snapshot(candidate), assets, candidate.size, 0).
    # If layout succeeds, normalize scroll to frame.effective_scroll.
    # If INVALID_SIZE, retain scroll until dimensions recover; no state is lost.
    # Increment revision once; freeze the finished candidate.
    # Append PublishView(make_snapshot(finished)) to requested effects.
    # Publish only immutable values. Do not actually send to a queue here.
    return Transition(finished, effects + (PublishView(snapshot),))
```

Keep assets as an immutable explicit dependency of the transition. Layout needs
marker lengths and wrapping widths to clamp scrolling accurately. Supplying assets
does not make a function effectful; loading them inside the function would.

## 4. Start and finish a turn

```text
def submit_turn(session: Session, assets: TerminalAssets) -> Transition:
    # PURE: if Busy/Stopping or draft.strip() is empty, return no-op.
    # Handle existing help / ? / exit / quit commands before creating a request:
    #   help/? -> notice and cleared draft; no model invocation.
    #   exit/quit -> Stopping + RequestApplicationQuit; no model invocation.
    # Other input preserves the user's original text rather than stripping it.

    request_id = session.next_request_id
    prepared = prepare_turn(session.conversation, session.draft.text)
    # Exactly one prepare_turn call. The worker must not append the user again.
    candidate = replace(session,
        phase=Busy(ActiveRequest(request_id, prepared)),
        turns=session.turns + (TurnView(request_id, session.draft.text, Pending()),),
        draft=Draft("", 0), scroll=0, notice=None,
        next_request_id=request_id + 1,
    )
    # Committed model context stays unchanged until a successful completion.
    return publish_change(session, candidate,
        (RequestReply(session.session_id, request_id, prepared),), assets)


def accept_reply(
    session: Session,
    event: ReplyFinished,
    assets: TerminalAssets,
) -> Transition:
    # PURE: reject if Stopping/Idle, wrong session, or wrong request identity.
    # A duplicate is rejected because Busy was already cleared on first delivery.
    # On Ok(reply): complete_turn(active.prepared, reply), update committed
    # conversation, and replace the matching TurnView outcome with Ok(reply).
    # On Err(error): keep committed conversation and set that turn's outcome to Err(error).
    # In either case: phase = Idle; preserve the draft/cursor typed during work.
    # Keep scroll, then let publish_change normalize it against the new layout.
    # Errors remain in turn history even when a later submit clears notice.
    return publish_change(session, updated_session, (), assets)


def update_session(
    session: Session,
    event: SessionEvent,
    assets: TerminalAssets,
) -> Transition:
    # PURE dispatcher; no Queue.get, Thread.start, random ID, or clock reads.
    # StopRequested takes precedence over normal editing:
    #   transition to Stopping, publish final view, start no new work.
    # When already Stopping, ignore all late input and completions.
    # ReplyFinished -> accept_reply(...).
    # Resized -> replace size, then publish_change(...).
    # KeyPressed(Submit) -> submit_turn(...).
    # KeyPressed(Quit), or EndOfInput with empty draft:
    #   transition to Stopping and request application quit.
    # KeyPressed(Scroll(n)) -> adjust offset, then normalize via publish_change.
    # Other keys -> edit_draft(...), then publish_change(...).
    # While Busy, editing and scrolling work; submission is a no-op.
    return transition
```

Do not use a result monad for every transition. Editing a valid immutable value
is not an external operation that needs an artificial `Ok`. Your `Result` remains
useful for request outcomes, layout validation, and execution failures.

## Checkpoint

Use a handwritten sequence before threading: submit A, type B, accept reply A.
The result should have a completed A and an untouched draft B. Replaying the same
initial state and events must produce equal transitions and effect descriptions.
Next: [effects and runtime](03-effects.md).

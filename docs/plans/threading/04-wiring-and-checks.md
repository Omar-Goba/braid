# Step 4: connect the pieces and retire the old loop

All code blocks in this chapter are typed pseudocode, not implementation code.

## 1. Supervisor: `effects/runtime/supervisor.py`

The main thread supervises lifecycle and routes input. It never calls
`complete_turn`, edits a draft, or waits for an LLM result. A signal handler should
only request shutdown; cleanup happens in ordinary main-thread control flow.

```text
def start_runtime(
    initial_conversation: State,
    client: OpenAI,
    assets: TerminalAssets,
    settings: RuntimeSettings,
) -> Result[Runtime, ExecutionError | TerminalError]:
    # EFFECT: create queues, latest-view slot, report channel, and stop signals.
    # 1. Start renderer with guarded launch; wait for ready using a finite timeout.
    #    During that wait, inspect reports: failed entry is a startup failure.
    # 2. Ask/read the initial terminal size through a startup value or renderer
    #    size event. init_session receives this value; it never reads the OS.
    # 3. init_session("main", initial_conversation, size); start_session(...).
    #    A literal unique root identity is enough for this single-session version.
    # 4. Start input only after the selected session exists and output is ready.
    # 5. Return Runtime with every successfully started resource registered.
    # On ANY failure: stop/join everything already started, restore screen and
    # input settings through their owning loops, return original + cleanup errors.
    # Do not lose the only handle to a thread between start and registration.
    # Before successful session startup, caller still owns client and must close
    # it on failure. After transfer, the session owns its safe eventual cleanup.
    return runtime_or_error


def supervise(runtime: Runtime) -> Result[None, ExecutionError | TerminalError]:
    # EFFECT: run on main thread. Use bounded queue waits so reports/signals matter.
    # Drain lifecycle reports between small batches of normal events; sustained
    # typing must not starve a renderer/coordinator failure or quit request.
    # InputKey(Quit), InputClosed, QuitRequested, SIGINT -> begin shutdown.
    # Other InputKey -> session.inbox as KeyPressed via send_event.
    # SizeChanged -> session.inbox as Resized via send_event.
    # A plain Ctrl-D goes to the session: only it knows whether draft is empty.
    # Expected request worker Exited(Ok) is housekeeping, not application quit.
    # A request's ChatError arrived as ReplyFinished, not a fatal thread report.
    # Input Exited(Ok) means EOF or requested stop: begin normal shutdown.
    # Unexpected renderer/session exit, or any thread Err -> fatal shutdown.
    # Failed routing -> fatal shutdown; never silently drop the event.
    # No inspecting or modifying another thread's local Session value.
    # No stdout/stderr during active rendering; report errors after restoration.
    return normal_quit_or_failure


def stop_runtime(
    runtime: Runtime,
    grace_seconds: float,
) -> Result[None, ExecutionError | TerminalError]:
    # EFFECT: idempotent coordinated cleanup on normal quit OR startup failure.
    # Compute one monotonic deadline and publish it with stop requests (see below).
    # Signal input stop and session stop out-of-band; stop routing new work.
    # Signal renderer stop immediately and close_views() to wake its wait.
    # Renderer finally restores normal screen; input finally restores termios.
    # Both can clean up concurrently: only renderer writes terminal sequences.
    # Session stops launching requests, cancels and joins its OWN workers.
    # Join renderer/input/coordinator against remaining deadline, not N * grace.
    # Drain final lifecycle reports; preserve both original and cleanup errors.
    # Request daemon beyond deadline -> explicit SHUTDOWN_TIMEOUT outcome.
    # A non-daemon thread still alive is a failed shutdown acceptance check:
    # never claim join(timeout) killed it. Investigate its blocking operation.
    # After renderer exits, main may write a final diagnostic to stderr.
    return cleanup_outcome
```

### Share the cleanup deadline

Use `request_stop` from chapter 3 to publish the same deadline to all stop signals.
Each loop observes `stop.event`; cleanup reads `cleanup_deadline`. The request
worker's cancellation flag remains an ordinary Event. This is runtime lifecycle
coordination, never a field in immutable `Session`.

Do not busy-spin joins. Small bounded waits let the coordinator observe an earlier
supervisor deadline while still retaining ownership of its worker handles.

## 2. Startup and entry point

`bootstrap` can retain its current tuple for now. This change does not require a
new settings hierarchy or another bootstrap abstraction. Configure finite request
timeouts and automatic retry behavior explicitly where the client is created.
For future sessions, each session runtime must receive its own resources rather
than accidentally sharing the root session's client and cancellation signals.

```text
def create_client(
    connection: ConnectionSettings,
) -> Result[OpenAI, StartupError]:
    # EFFECT: retain existing construction/validation and return type.
    # Add an explicit finite SDK timeout and max_retries=0 for this milestone.
    # Keep transport settings out of Session; do not log credentials.
    return client_or_error


def main() -> int:
    # EFFECT / process boundary: bootstrap using existing Result handling.
    # Validate both stdin and stdout are interactive BEFORE starting UI threads.
    # Build RuntimeSettings in effects (named values, consistent units).
    # start_runtime(...); on startup Err, print only after rollback restored TTY.
    # supervise(runtime), always followed by stop_runtime(...) in finally.
    # KeyboardInterrupt/SIGINT requests the same shutdown path as normal quit.
    # Preserve supervisor failure AND cleanup failure; neither overwrites the other.
    # Success/normal quit -> 0; startup/runtime/cleanup failure -> nonzero.
    # Returning an exit code here is appropriate; this is the process boundary.
    return exit_code
```

Suggested initial settings: 512 events per FIFO, 50ms event-send and loop-poll
timeouts, a finite renderer readiness timeout, a short shutdown grace period, and
a separately configured finite provider timeout. Choose actual startup/network
values for your environment; do not confuse milliseconds in the throbber asset
with seconds in queue/clock/SDK APIs.

## 3. Migrate in reviewable slices

| Slice | Work | Verify before proceeding |
| --- | --- | --- |
| A | Add immutable types, key decoding, draft editing, and session transitions | No core import reaches effects; transition replay works |
| B | Extract pure wrapping/layout from old terminal module | Existing visual fixtures still wrap and pad correctly |
| C | Add channels and guarded thread launcher | Reliable delivery failures surface; latest view replaces safely |
| D | Add session runtime using fake request adapter | Worker cannot mutate state; coordinator handles input during blocked work |
| E | Add independent input and renderer loops | Input never draws; animation and resize work without typing |
| F | Wire startup, supervisor, cleanup, and main | Normal quit, partial startup, failure, and busy quit restore terminal |
| G | Remove old interactive paths and update imports | No references to callback redraw, old start_request, or old main_loop remain |

Keep the existing CLI runnable until slice F. For the module-to-package terminal
move, put only deliberate temporary re-exports in `effects/terminal/__init__.py`
if necessary to preserve callers between slices; remove them once migrated.
Do not leave both `effects/terminal.py` and a package of the same name in the final
tree. Replace/move them in one slice so import resolution stays unambiguous.

### Existing function migration inventory

| Current function / object | Final treatment |
| --- | --- |
| `State`, message helpers, `iter_states`, `get_conversation` | Retain in `core/state.py` |
| `Reply`, `prepare_turn`, `complete_turn` | Retain in `core/turn.py`; called by pure session decisions |
| `Ok`, `Err`, map/bind/traverse | Retain existing result implementation |
| `Throbber`, `TerminalAssets` | Move definitions to `core/terminal/model.py`; loaders import them |
| Wrapping/width/prompt helpers | Move to `core/terminal/render.py`; freeze exposed row collections |
| `build_buffer` | Replace with pure `build_frame` over Snapshot/TurnView |
| `draw_buffer`, `draw_input`, `position_input_cursor` | Pure calculations move into `build_frame`; ANSI output becomes `draw_frame` |
| `render_frame` | Replace with renderer loop calling pure layout then output |
| `_read_input`, `read_input` | Replace with `decode_keys`, `edit_draft`, and `run_input` |
| `interpret_response`, `request_reply` | Retain provider behavior; no scheduling |
| `call_llm` | Remove from interactive path; coordinator prepares/completes |
| `_run_request`, `start_request` | Replace with session-owned runtime worker |
| `main_loop` | Replace with per-session `run_session` and main-thread `supervise` |
| `main` | Bootstrap, lifecycle, Result reporting, exit code only |
| Asset/settings loaders and parsers | Retain, apart from imports for moved asset types |

## 4. Acceptance scenarios

Use inline or temporary checks and delete temporary test files afterward, as
requested. These are behavior checks, not tests that merely mirror helpers.
Use a real pseudo-terminal for input/ANSI/cleanup checks; captured strings alone
cannot prove terminal modes are restored. Use fake providers first; no API spend
is needed to validate threading.

| Scenario | What must hold |
| --- | --- |
| Pure replay | Same initial session, assets, events -> same transitions and effect tuples; original values unchanged |
| Blocked fake request | A controlled Event blocks the provider; editing, scrolling, throbber ticks, and resizing continue |
| Busy Enter | No second request starts; newly typed draft survives |
| Reply while typing | Only matching turn completes; current draft/cursor survive |
| Success then duplicate | Second completion changes neither history nor usage |
| Wrong session/request | Ignored; cannot change another turn or clear Busy |
| Model Err / worker start failure | Session returns Idle; failed turn stays marked; draft preserved |
| Unexpected worker exception | Identified ChatError completion or fatal report reaches supervisor; never silent Busy forever |
| Chunked keyboard input | Split UTF-8 and split escape keys decode correctly; unsupported escapes do not insert garbage |
| Styling and width | ANSI SGR, wide characters, multi-line markers, exact-width lines, empty and tall histories render correctly |
| Scroll limits | Repeated scroll beyond top, scroll back down, and resize keep clamping coherent |
| Tiny terminal and recovery | No crashing/spinning; recover layout when size becomes usable; retain draft/history |
| Slow renderer | Latest snapshot wins; keys and model outcomes are not dropped |
| Saturated reliable inbox | Bounded send failure causes a reported stop, not deadlock or silent input loss |
| Idle waits | No continuous full redraw; no unbounded busy loop |
| Normal and busy quit | Stop routing, restore screen and termios, bounded cleanup; late replies cannot resurrect UI |
| Uncooperative fake provider | Shutdown reports timeout; daemon fallback permits exit; no false claim that thread was killed |
| Partial startup failure | Every already-started component is stopped; client ownership/cleanup is accounted for |
| Non-daemon leak | Input/render/coordinator are all joined after normal shutdown |
| Import smoke check | Import packages starts no threads, opens no TTY, makes no requests |

For fake requests, use barriers/events to prove ordering; avoid arbitrary long
sleeps. Instrument thread identity to verify only output owns stdout and only the
session coordinator commits that session's state.

## 5. Free-threaded Python is a separate verification step

The inspected `.venv` was Python 3.14.0 with `Py_GIL_DISABLED` false and the GIL
enabled after importing OpenAI. Do not assume the version number means no GIL.
That observation is a snapshot of the environment, not a permanent repo property.

After installing/selecting a free-threaded build, verify both build capability and
runtime GIL state after importing dependencies. Run the same acceptance scenarios
there, and separately use a controlled CPU workload on two workers to demonstrate
parallel execution. A responsive throbber during network I/O proves concurrency,
not CPU parallelism. Package metadata alone cannot enforce the desired build.

## Done means

One live session owns a coordinator and its request work. Input and rendering stay
responsive independently. Pure core functions describe decisions; effects execute
them. Identity and lifecycle boundaries leave room for future sessions without
implementing their communication or child-lifetime policies in this milestone.

No commits or project-code changes are part of writing this plan. When you later
implement it, keep commits atomic by the slices above and leave temporary tests
out of those commits.

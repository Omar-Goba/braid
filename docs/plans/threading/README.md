# Threading implementation plan

## 1. Start with the filesystem

This is the proposed final structure. Create folders as their chapter starts,
rather than moving everything at once. Only documentation was changed while
writing this plan; every Python change below is work for you to implement.

```text
docs/
  README.md
  TODO.md
  plans/
    threading/
      README.md                     # This plan and reading order
      reference.md                  # Decisions, Mermaid state machine, AC
      01-model.md                   # Immutable objects and message vocabulary
      02-pure-functions.md          # Editing, layout, and session transitions
      03-effects.md                 # Channels, terminal threads, session runtime
      04-wiring-and-checks.md        # Supervisor, main, migration, verification
  reference/
    openai-response.md              # Former notes.md; content preserved

src/braid/
  main.py                          # Bootstrap + invoke supervisor + exit code
  core/
    config.py                      # Keep existing configuration
    errors.py                      # Keep errors; add execution errors
    result.py                      # Keep your Ok / Err and combinators
    state.py                       # Keep immutable conversation chain
    turn.py                        # Keep Reply, prepare_turn, complete_turn
    session/
      __init__.py                  # Small explicit exports, no startup effects
      model.py                     # Session, phases, turn records
      events.py                    # Session events and effect descriptions
      update.py                    # Pure session decisions
    terminal/
      __init__.py
      model.py                     # Keys, draft, size, snapshot, frame, assets
      input.py                     # Pure key decoding and draft editing
      render.py                    # Pure wrapping, layout, cursor calculations
  effects/
    assets.py                      # File/JSON loading; uses core asset types
    startup.py                     # Settings, initial State, client construction
    llm.py                         # Request + response interpretation; no threads
    terminal/
      __init__.py
      input.py                     # Read bytes and emit keys; never draw
      output.py                    # Own stdout, resizing observation, animation
    runtime/
      __init__.py
      channels.py                  # Reliable messages + latest snapshot slot
      session.py                   # Session coordinator and its request worker
      supervisor.py                # Application lifetime, routing, cleanup
```

### Why these changes?

| Change                                                 | Reason                                                                                                                       |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Add `core/session/`                                    | Session data, its protocol, and its decisions are one responsibility; they deserve a home separate from conversation history |
| Add `core/terminal/`                                   | Editing and layout are pure calculations; they should not depend on stdin, stdout, queues, or threads                        |
| Replace `effects/terminal.py` with `effects/terminal/` | Reading input and writing output now have different owners and lifetimes                                                     |
| Add `effects/runtime/`                                 | Scheduling belongs to the runtime, rather than being hidden inside the LLM adapter                                           |
| Keep `state.py` and `turn.py`                          | They already represent the pure conversation work we need; do not replace them with a threading framework                    |
| Put terminal asset types in the core                   | Pure rendering needs their values; importing the file-loading module would reverse the dependency direction                  |
| Keep runtime types outside core                        | Thread handles, queues, locks, clients, and stop signals are resources, not immutable session state                          |

Every new package needs an `__init__.py`. Keep these files explicit and small;
do not eagerly import all effects or create runtime resources during import.
Keep your section comments, explanatory docstrings, and import ordering by length.

Dependency direction:

```text
main -> effects/runtime -> core/session -> core/terminal
           |                  |
           +-> effects/llm     +-> existing state / turn / result
           +-> effects/terminal

core never imports effects
```

## 2. The first version we are actually building

One session, one coordinator thread, at most one active model invocation.
Input and output each have a persistent thread. A request gets a session-owned
worker thread. The coordinator keeps handling events while the worker blocks.

```text
INPUT THREAD -- keys --> MAIN / SUPERVISOR -- routed keys --> SESSION MAILBOX
                               ^                              |
                               |                              v
                          lifecycle reports             SESSION THREAD
                               ^                         pure decisions
                               |                          /          \
RENDER THREAD -- resize/failure-+             latest snapshot      RequestReply
     ^                                             |                  |
     +---------------------------------------------+           REQUEST WORKER
                                                                    |
                                      SESSION MAILBOX <-- ReplyFinished
```

Queueing messages, steering, multiple interactive sessions, tool execution,
subagent creation, cross-session calls, and configurable child lifetimes are
deferred. Preserve session/request identity and session-owned resources now so
those features have an explicit place later. Do not build their frameworks now.

## 3. Follow these chapters in order

| Step | Read / implement                             | Stop when                                                                       |
| ---- | -------------------------------------------- | ------------------------------------------------------------------------------- |
| 1    | [Immutable model](01-model.md)               | You can describe a session and its messages without importing any effects       |
| 2    | [Pure functions](02-pure-functions.md)       | A handwritten event sequence produces the expected states and requested effects |
| 3    | [Effects and runtime](03-effects.md)         | A blocked fake request leaves input, animation, and the coordinator responsive  |
| 4    | [Wiring and checks](04-wiring-and-checks.md) | The real CLI uses the new path and passes the acceptance scenarios              |

The code blocks are **typed pseudocode**, not copy-and-paste Python. `record`,
`variant`, `replace`, `match`, and descriptive operations express intent. Every
proposed function has a contract and comments; standard queue/thread/lock/clock
operations inside the blocks are library primitives, not additional helpers to
implement. Existing helpers whose behavior is retained are inventoried separately.

Names are working names. In particular, no `AppState` is introduced.

## 4. Two assumptions to keep moving

1. A failed user turn stays in the visible transcript, but is excluded from later
   model input by default. This is a proposed default, not an earlier agreement.
   Model history and display history are separate below so changing that policy
   does not require changing the threading design.
2. This milestone has a bounded request timeout, disabled automatic SDK retries,
   and a bounded shutdown wait. A blocked Python thread cannot be forcibly killed.
   Chapter 3 documents the last-resort daemon-worker behavior explicitly.

See the [reference](reference.md) for the agreed high-level state machine.

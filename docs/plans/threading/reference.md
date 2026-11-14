# Threading reference

Read the [implementation plan](README.md) for the proposed filesystem and typed
pseudocode. This page records the high-level decisions and acceptance criteria.

Proposed design for the first threading milestone. Names are provisional. This
describes intended behavior, not the current implementation.

Each session has its own coordinator thread that processes its mailbox
sequentially. Its decision function is pure:
current state + event → next state + descriptions of requested effects.
The runtime executes those effects using queues, threads, clients, and terminal I/O.
The main thread supervises application lifecycle; it does not apply session
conversation transitions. The first milestone implements a single session.

## Session state machine

This diagram covers one session after startup. Editing, scrolling, and resizing
remain available while a request runs. Message queueing, steering, subagents, and
tool execution are deferred.

```mermaid
stateDiagram-v2
    [*] --> Idle: Startup succeeds

    Idle --> Idle: Edit / scroll / resize / blank submit
    Idle --> Busy: Submit nonempty draft
    Busy --> Busy: Edit / scroll / resize
    Busy --> Busy: Submit / preserve draft, do not start work
    Busy --> Idle: Matching reply succeeds
    Busy --> Idle: Matching request fails or cannot start
    Idle --> Idle: Ignore obsolete completion
    Busy --> Busy: Ignore obsolete completion

    Idle --> Stopping: Quit / terminal failure
    Busy --> Stopping: Quit / terminal failure
    Stopping --> Stopping: Ignore late completions
    Stopping --> [*]: Shutdown policy completes and terminal is restored
```

| Transition | State change | Requested effects |
| --- | --- | --- |
| Idle → Busy | Prepare pending conversation, clear draft, record request identity, clear old error | Start request; publish render snapshot |
| Busy → Idle: success | Complete the pending turn; clear active request; preserve any newly typed draft | Publish render snapshot |
| Busy → Idle: failure | Retain the submitted user message with an explicit failed-turn status; clear active request; preserve any newly typed draft | Publish render snapshot |
| Edit / scroll / resize | Update draft, cursor, scroll offset, or dimensions | Publish render snapshot |
| Submit while busy | Preserve draft and current request | No new work |
| Obsolete completion | Leave state unchanged | None |
| Quit / terminal failure | Enter stopping phase; accept no new work | Request runtime shutdown |

A completion matches only when its session and request identities match the
active request. Duplicate completions are obsolete once that request is cleared.

Agreed: a failed request leaves the submitted user message visible with an explicit
failed-turn status. This status must remain associated with that turn, rather than
disappear when a later request clears the current error. Whether failed turns are
included in subsequent model input remains a separate decision.

Shutdown stops new work, signals cooperative cancellation, restores the terminal
promptly, and gives workers a bounded cleanup period. Late replies are ignored.
Quit must not wait indefinitely for an LLM. Transport timeouts or cancellation
are needed because a cancellation signal alone cannot stop a blocked network call.
The cleanup deadline and transport details remain implementation decisions.

## Session boundaries and future behavior

These decisions constrain the design; multi-session execution, subagents, and
cross-session function calls are outside the current milestone.

| Decision | Agreed behavior |
| --- | --- |
| Session ownership | Each session owns its conversation history and its threads |
| Session coordinator | Each session owns a dedicated coordinator thread and mailbox; it processes events sequentially |
| LLM concurrency | At most one active LLM invocation per session |
| Subagents | Each subagent has its own session and follows the same rules |
| Communication | Sessions communicate through function calls; they do not mutate each other's state |
| Call modes | Future calls support both waiting for a result and returning a task handle |
| Lifetime | An explicit option selected when a session is created determines whether it stops with its parent or continues independently |
| Default lifetime | Stop with the parent unless explicitly configured otherwise |
| Shared terminal | Input and rendering are application infrastructure serving sessions |

Session identity, creator identity, and lifetime policy are separate concepts.
Cross-session waiting-cycle detection and the exact communication protocol are
deferred. One active turn per session remains the simpler current-version rule;
there is no message queueing or steering yet.

## Ownership

| Owner | Owns | Boundary |
| --- | --- | --- |
| Input thread | Keyboard reading and decoding | Emits key events; does not modify the draft or draw |
| Main thread / supervisor | Application lifecycle, session registry, and input routing | Starts and stops session runtimes; does not mutate session state |
| Session coordinator thread | That session's authoritative state and mailbox event ordering | Applies pure transitions; dispatches effects; never waits synchronously for model or tool work |
| Renderer thread | Terminal output, last drawn frame, animation timing | Draws immutable snapshots; never changes conversation state |
| Session-owned worker threads | Execution of that session's model requests | Receive immutable inputs; report identified results; never draw |
| Runtime | Thread and queue lifecycle, scheduling, external resources | Keeps worker ownership explicit per session; executes effect descriptions and routes outcomes back as events |

The implementation plan assigns terminal-size observation to the renderer.
Terminal acquisition and restoration must be coordinated with the renderer so
terminal writes never overlap.

Input is routed to the selected session's mailbox. Worker outcomes go directly
to their owning session's mailbox. Session snapshots carry session identity so
the renderer can select the intended view. The supervisor handles application
quit and routes session shutdown requests. Exact routing mechanics are deferred.

## Messages

| Message | Direction | Payload / meaning |
| --- | --- | --- |
| `KeyPressed` | Input → coordinator | Decoded editing, submission, scrolling, or quit input |
| `TerminalResized` | Size observer → coordinator | New terminal dimensions |
| `ReplyFinished` | Worker runtime → coordinator | Session identity, request identity, and `Result[Reply, ChatError]`; includes failure to start |
| `RequestReply` | Coordinator → worker runtime | Session identity, request identity, and immutable conversation input |
| `RenderSnapshot` | Coordinator → renderer | Immutable presentation data, dimensions, draft, cursor, scroll position, busy status, and error |
| `Shutdown` | Coordinator → runtime | Stop accepting work and begin coordinated cleanup |

Events report what happened; effect descriptions request work. A successful
`Ok`/`Err` delivery alone does not identify which session or request produced it.

## Session coordinator state

Working description only; the type name will be chosen later. Existing `State`
continues to describe conversation history.

| Field / group | Purpose |
| --- | --- |
| Conversation | Current committed `State` |
| Pending turn | Prepared conversation used by the active request and displayed while waiting |
| Phase | Idle, busy, or stopping |
| Active request | Request identity when busy; absent when idle |
| Draft and cursor | Editable input, including text typed during a request |
| Scroll offset | Current transcript viewport |
| Terminal dimensions | Input for pure layout calculations |
| Last error | User-facing failure information, if present |
| Failed-turn information | Persistent association between a failed submitted turn and its failure status; representation remains open |

Busy requires a pending turn and active request; idle has neither. These should
eventually be represented so contradictory combinations cannot be constructed.
Session identity accompanies routed work; the future representation of multiple
sessions is deferred. Clients, queues, threads, and clocks stay outside this state.
The implementation plan refines these conceptual fields into a phase union,
committed model history, and separate immutable visible turn records.

Snapshots must be immutable through their nested contents. Frozen dataclasses
containing mutable lists do not provide that guarantee on their own.

## First milestone acceptance criteria

| Criterion | Observable evidence |
| --- | --- |
| Input remains responsive | Edit a draft and scroll while a fake model request is deliberately blocked |
| Rendering progresses independently | Throbber animates and resizing updates the layout during that blocked request |
| Terminal output has one owner | Input and worker threads never write to the terminal |
| One active turn per session | Enter while busy neither starts work nor clears the draft |
| Results are associated correctly | Obsolete and duplicate completions cannot alter current conversation state |
| Core decisions remain pure | The same state and event produce the same next state and effect descriptions |
| Failures return through results | Worker/start failures reach the coordinator as identified `Err` outcomes |
| Shutdown is explicit | Quit restores terminal state and handles workers according to the agreed shutdown policy |

## Next decisions

1. Decide whether failed turns enter subsequent model input.
2. Choose state and message names, then their immutable data shapes.
3. Define the pure transitions before implementing thread wiring.
4. Establish bounded worker scheduling and queue delivery policies.
5. Validate the milestone with a blocked fake request before adding more concurrency.

Separate follow-up: provision and verify a free-threaded Python build before
claiming CPU parallelism. Responsive I/O alone does not demonstrate execution
without the GIL.

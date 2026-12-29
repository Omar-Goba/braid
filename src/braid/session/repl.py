"""Read commands, present tool approvals and follow one turn at a time."""

### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.terminal import (
    InterruptConsumer,
    input as keyboard,
    TerminalAssets,
    TerminalError,
    layout,
    output,
)
from braid.fp import trampoline, Result, result, Bounce, Step, Done, Ok
from .commands import ControlCommand, parse_command, Command, Submit
from braid.conversation import state as history, State, Role
from braid.permissions import ApprovalRequest
from .turn import TurnLauncher, TurnHandle

### ~~~ STATE MANAGEMENT ~~~ ###
HELP_MESSAGE = "Commands: help, exit, quit | Scroll: Ctrl-K up, Ctrl-J down"


### ~~~ FUNCTIONS ~~~ ###
def _handle_approval(
    request: ApprovalRequest,
    display_state: State,
    terminal_assets: TerminalAssets,
    consume_interrupt: InterruptConsumer,
) -> Result[None, TerminalError]:
    """Ask for permission to run one tool and send the decision to the caller.

    Only a single y or Y approves the call. Empty input, EOF and Ctrl-C at
    the prompt deny this call. If terminal I/O fails, send a denial before
    returning the error so the tool can stop waiting.

    Args:
        request: Tool call and the callback that receives the decision.
        display_state: Conversation including the provisional user message.
        terminal_assets: Banner and prompt markers for redraws.
        consume_interrupt: Check for and clear a pending Ctrl-C while reading.

    Returns:
        Ok(None) after either decision, or Err with the terminal failure.
    """
    ### Format the approval prompt ###
    formatted_prompt = layout.format_approval_prompt(request.tool_call)

    ### Construct a redraw partial, similarly to _idle ###
    redraw = partial(
        output.render_frame,
        terminal_assets=terminal_assets,
        cur_state=display_state,
        status=formatted_prompt,
    )

    ### Read the user's decision ###
    user_decision_result = keyboard.read_approval(redraw, consume_interrupt)

    ### Respond to the request ###
    decision: bool = result.unwrap_or(user_decision_result, False)
    response = result.then(
        user_decision_result,
        Ok(request.respond(decision)),
    )

    return response


def run(
    consume_interrupt: InterruptConsumer,
    turn_launcher: TurnLauncher,
    state: State,
    terminal_assets: TerminalAssets,
) -> Result[None, TerminalError]:
    """Run the interactive loop for one session.

    Only an uninterrupted success replaces the committed conversation.
    Launch and turn failures return to idle with an error message. While a
    turn is pending, the loop handles tool approvals between outcome polls.

       quit / Ctrl-C          prompt                started
        DONE ◄────────── IDLE ───────────────────► SUBMIT ──────► BUSY
                          ▲                          │             │
                          ├─ Ctrl-C / launch error ──┘             │
                          ├─ Result ready ─────────────────────────┤
                          │                                        │ Ctrl-C while
                          │                                        ▼ pending
                          └─ Discard result ────────────────── CANCELLING

    Args:
        consume_interrupt: Check for and clear a pending Ctrl-C.
        turn_launcher: Start a turn from a conversation and a prompt, returning
            a handle for polling, cancellation and approval requests.
        state: Committed conversation at session start.
        terminal_assets: Banner, prompt markers and throbber timing and frames.

    Returns:
        Ok(None) on quit, EOF or Ctrl-C at the idle prompt. A terminal
        failure ends the loop with Err.
    """
    ### initialize the status message ###
    throbber = terminal_assets.throbber
    timeout = throbber.interval / 1000

    def _idle(
        current_state: State, current_status: str
    ) -> Step[Result[None, TerminalError]]:
        """Read one line and dispatch a command or a new prompt.

        Args:
            current_state: Last committed conversation.
            current_status: Help text, an error message or an empty string.

        Returns:
            A step that stays idle for help or blank input, submits a prompt,
            or ends the session on quit, interruption, EOF or terminal failure.
        """
        ### prepare a useful partial ###
        redraw = partial(
            output.render_frame,
            terminal_assets=terminal_assets,
            cur_state=current_state,
            status=current_status,
        )
        ### read an editable input without scrolling the conversation ###
        input_result = keyboard.read_input(redraw, consume_interrupt)

        ### handle the result of the input read ###
        if not result.is_ok(input_result):
            return Done(input_result)
        user_input = input_result.value

        ### parse and check for special commands ###
        parsed_command: Command = parse_command(user_input)
        match parsed_command:
            case ControlCommand.Quit:
                return Done(Ok(None))
            case ControlCommand.Help:
                return Bounce(lambda: _idle(current_state, HELP_MESSAGE))
            case ControlCommand.Ignore:
                return Bounce(lambda: _idle(current_state, ""))
            case Submit(prompt=prompt):
                return Bounce(lambda: _submit(current_state, prompt))

    def _submit(
        current_state: State, user_input: str
    ) -> Step[Result[None, TerminalError]]:
        """Start a turn and prepare the display while its outcome is pending.

        Keep the last committed conversation available for cancellation or
        failure. The provisional view includes the prompt so the user can
        see it during animation and tool approval.

        Args:
            current_state: Committed conversation before this submission.
            user_input: Prompt text with its original spacing and case.

        Returns:
            A step that enters busy, returns to idle on an early interrupt
            or launch failure, or ends the session on a rendering error.
        """
        ### capture an interruption asap and go back to idle ###
        if consume_interrupt():
            return Bounce(lambda: _idle(current_state, ""))

        ### capture the user input in the conversation history ###
        display_state = history.append_message(
            current_state,
            user_input,
            Role.USER,
        )

        ### prepare the throbber ###
        animate = output.make_animator(
            terminal_assets,
            display_state,
        )
        drawn = animate()
        if not result.is_ok(drawn):
            return Done(drawn)

        ### run the turn launcher ###
        turn_handle_result = turn_launcher(current_state, user_input)
        if not result.is_ok(turn_handle_result):
            status = f"Error: {turn_handle_result.error.message}"
            return Bounce(lambda: _idle(current_state, status))
        turn_handle = turn_handle_result.value

        ### prepare the handler for approval requests ###
        handle_approval = partial(
            _handle_approval,
            display_state=display_state,
            terminal_assets=terminal_assets,
            consume_interrupt=consume_interrupt,
        )

        ### functions to abuse closure ###
        def on_pending() -> Result[None, TerminalError]:
            """Handle one waiting approval or advance the throbber one frame.

            Returns:
                Ok(None) after handling the request or drawing the frame,
                or Err if terminal input or rendering fails.
            """
            ### run the request for approval ###
            request = turn_handle.poll_approval()

            ### create a routine for both cases and run it ###
            routine = animate if request is None else partial(handle_approval, request)
            routine_result = routine()

            ### homenise the result ###
            homogenized_result = result.then(
                routine_result,
                Ok(None),
            )

            return homogenized_result

        ### transition to the response awaiting loop ###
        return Bounce(lambda: _busy(current_state, turn_handle, on_pending, animate))

    def _busy(
        current_state: State,
        turn_handle: TurnHandle,
        on_pending: Callable[[], Result[None, TerminalError]],
        animate: Callable[[], Result[int, TerminalError]],
    ) -> Step[Result[None, TerminalError]]:
        """Poll the active turn and give Ctrl-C priority over its outcome.

        If an interrupt and an outcome arrive together, discard the outcome.
        If the turn is still pending, request cancellation and wait for it
        to finish before accepting another prompt.

        Args:
            current_state: Conversation to keep if the turn fails or is cancelled.
            turn_handle: Operations for the active turn.
            on_pending: Handle an approval or animate after a poll times out.
            animate: Draw the throbber while cancellation is pending.

        Returns:
            A step that polls again, waits for cancellation, returns to idle
            with the chosen conversation, or ends the session on terminal error.
        """
        ### poll the results if ready ###
        outcome = turn_handle.poll(timeout)

        ### check for interruptions ###
        if consume_interrupt():
            if outcome is None:
                turn_handle.cancel()
                return Bounce(lambda: _cancelling(current_state, turn_handle, animate))
            return Bounce(lambda: _idle(current_state, ""))

        ### here we are just waiting ###
        if outcome is None:
            homogenized_result = on_pending()
            if not result.is_ok(homogenized_result):
                return Done(homogenized_result)

            return Bounce(
                lambda: _busy(current_state, turn_handle, on_pending, animate)
            )

        if not result.is_ok(outcome):
            return Bounce(
                lambda: _idle(
                    current_state,
                    f"Error: {outcome.error.message}",
                )
            )

        return Bounce(lambda: _idle(outcome.value, ""))

    def _cancelling(
        current_state: State,
        turn_handle: TurnHandle,
        animate: Callable[[], Result[int, TerminalError]],
    ) -> Step[Result[None, TerminalError]]:
        """Wait for a cancelled turn to finish and discard its outcome.

        Consume repeated interrupts and advance the throbber on each timeout.
        Cancellation has already closed the turn's approval channel.

        Args:
            current_state: Committed conversation to restore when the turn ends.
            turn_handle: Handle for the turn that received the cancellation request.
            animate: Draw the next frame while waiting.

        Returns:
            A step that keeps waiting, resumes idle with the previous
            conversation, or ends the session on a rendering error.
        """
        ### poll the results if ready ###
        outcome = turn_handle.poll(timeout)

        ### consume any repeated interrupts ###
        _ = consume_interrupt()

        ### if outcome is still pending animate ###
        if outcome is None:
            animate_result = animate()

            if not result.is_ok(animate_result):
                return Done(animate_result)

            return Bounce(lambda: _cancelling(current_state, turn_handle, animate))

        return Bounce(lambda: _idle(current_state, ""))

    return trampoline.run(_idle(state, ""))


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

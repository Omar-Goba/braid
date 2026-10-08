### GLOBAL IMPORTS ###
# None

### LOCAL IMPORTS ###
import .state as st

### STATE MANAGEMENT ###
# None


def prepare_turn(stat: st.State, prompt: str) -> st.State:
    """
    Prepares a new turn in the conversation by appending the user prompt to the state.
    Args:
        stat (State): The current state of the conversation.
        prompt (str): The user prompt to append.
    Returns:
        new_state (State): The updated state with the new user prompt.
    """
    new_state = st.append_message(
        content=prompt,
        role=st.Role.USER,
        state=stat,
    )
    return new_state

def complete_turn(state: st.State, reply: tuple[str, int, int]) -> st.State:
    """
    Completes the current turn in the conversation by appending the LLM's response to
    the state.
    Args:
        state (State): The current state of the conversation.
        reply (tuple[str, int, int]): A tuple containing the LLM's response text,
            input tokens, and output tokens.
    Returns:
        new_state (State): The updated state with the LLM's response appended.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` AND `request_reply` to have been called before this
        stage.
        > this is subject to change when we do tool calls
    """
    ### update the state with the response ###
    new_state = st.append_message(
        content=reply[0],
        role=st.Role.ASSISTANT,
        usage=st.Usage(
            input_tokens=reply[1],
            output_tokens=reply[2],
        ),
        state=state,
    )
    return new_state

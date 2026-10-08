### GLOBAL IMPORTS ###
# None

### LOCAL IMPORTS ###
from ..core import state as st
from ..core import turn

### STATE MANAGEMENT ###
# None


def request_reply(state: st.State) -> tuple[str, int, int]:
    """
    Requests a reply from the LLM based on the current state of the conversation.
    Args:
        state (State): The current state of the conversation.
    Returns:
        response_text (str): The text of the LLM's response.
        input_tokens (int): The number of input tokens used in the request.
        output_tokens (int): The number of output tokens generated in the response.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` to have been called before this stage.
        > this is subject to change when we do tool calls
    """
    ### transform the logs to a dict object to be passed ###
    conversation: list[dict] = st.get_conversation(state)

    ### make the call ###
    response_object = state.client.responses.create(
        model=state.config.model,
        input=conversation,  # type: ignore
    )

    ### get the data we need ###
    response_text: str = response_object.output[0].content[0].text  # type: ignore
    input_tokens: int = response_object.usage.input_tokens  # type: ignore
    output_tokens: int = response_object.usage.output_tokens  # type: ignore

    reply = (
        response_text,
        input_tokens,
        output_tokens,
    )

    return reply


def call_llm(state: st.State, prompt: str) -> st.State:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        new_state (State): The new state after the LLM call.
    """
    ### 1. Prepare the turn (pure) ###
    new_state = turn.prepare_turn(state, prompt)

    ### 2. Request a reply (impure) ###
    reply = request_reply(new_state)

    ### 3. Complete the turn (pure) ###
    new_state = turn.complete_turn(new_state, reply)

    return new_state


if __name__ == "__main__":
    print("hello")
    print(call_llm(st.init_state(), "Hello, world!"))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

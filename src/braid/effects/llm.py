### GLOBAL IMPORTS ###
from openai import OpenAI


### LOCAL IMPORTS ###
from ..core.state import State, get_conversation
from ..core.turn import Reply, prepare_turn, complete_turn

### STATE MANAGEMENT ###
# None


### ~~~ FUNCTIONS ~~~ ###


def request_reply(state: State, client: OpenAI) -> Reply:
    """
    Requests a reply from the LLM based on the current state of the conversation.
    Args:
        state (State): The current state of the conversation.
    Returns:
        reply (Reply): A Reply object containing the LLM's response text, input tokens,
            and output tokens.
    Assumption:
        the incoming state must have the appended user state thus we require the
        function `prepare_turn` to have been called before this stage.
        > this is subject to change when we do tool calls
    """
    ### transform the logs to a dict object to be passed ###
    conversation: list[dict] = get_conversation(state)

    ### make the call ###
    response_object = client.responses.create(
        model=state.config.model,
        input=conversation,  # type: ignore
    )

    ### get the data we need ###
    response_text: str = response_object.output_text
    usage = response_object.usage

    ### validate the usage object and extract tokens ###
    if response_object.status != "completed":
        raise ValueError(
            f"LLM call failed with status: {response_object.status}. "
            f"Response object: {response_object}"
        )
    if usage is None:
        raise ValueError("Usage object is None. Cannot extract token counts.")
    if response_text.strip() == "":
        raise ValueError("Response text is empty. Response contains no usable text.")

    reply = Reply(
        response_text,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )

    return reply


def call_llm(state: State, client: OpenAI, prompt: str) -> State:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        new_state (State): The new state after the LLM call.
    """
    ### 1. Prepare the turn (pure) ###
    new_state = prepare_turn(state, prompt)

    ### 2. Request a reply (impure) ###
    reply = request_reply(new_state, client)

    ### 3. Complete the turn (pure) ###
    new_state = complete_turn(new_state, reply)

    return new_state


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

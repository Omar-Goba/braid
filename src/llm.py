### GLOBAL IMPORTS ###
# None

### LOCAL IMPORTS ###
import state as st

### STATE MANAGEMENT ###
# None


def call_llm(state: st.State, prompt: str) -> st.State:
    """
    Calls the LLM with the given prompt and creates a new state and returns it.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        new_state (State): The new state after the LLM call.
    """
    ### add the user prompt to the state chain ###
    s_user = st.append_message(
        content=prompt,
        role=st.Role.USER,
        state=state,
    )

    ### transform the logs to a dict object to be passed ###
    conversation: list[dict] = st.get_conversation(s_user)

    ### make the call ###
    response_object = state.client.responses.create(
        model=state.config.model,
        input=conversation,  # type: ignore
    )

    ### get the data we need ###
    response_text: str = response_object.output[0].content[0].text  # type: ignore
    input_tokens: int = response_object.usage.input_tokens
    output_tokens: int = response_object.usage.output_tokens

    ### update the state with the response ###
    new_state = st.append_message(
        content=response_text,
        role=st.Role.ASSISTANT,
        usage=st.Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        ),
        state=state,
    )
    return new_state


if __name__ == "__main__":
    print("hello")
    print(call_llm(st.init_state(), "Hello, world!"))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

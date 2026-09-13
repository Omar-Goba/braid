### GLOBAL IMPORTS ###
from dataclasses import asdict

### LOCAL IMPORTS ###
import state as st

### STATE MANAGEMENT ###


def call_llm(state: st.State, prompt: str) -> str:
    """
    Calls the LLM with the given prompt and returns the response.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        str: The response from the LLM.
    """
    ### add the user prompt to the state chain ###
    s_user = st.append_message(content=prompt, role=st.Role.USER, state=state)

    ### transform the logs to a dict object to be passed ###
    conversation: list[dict] = st.get_conversation(s_user)
    __import__("pprint").pprint((conversation))

    return ""


if __name__ == "__main__":
    print(call_llm(st.init_state(), "Hello, world!"))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

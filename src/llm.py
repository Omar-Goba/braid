### GLOBAL IMPORTS ###
from dotenv import load_dotenv
from openai import OpenAI
import os

### LOCAL IMPORTS ###
# None

### STATE MANAGEMENT ###
load_dotenv()


def call_llm(prompt: str, model: str = "gpt-4") -> str:
    """
    Calls the LLM with the given prompt and returns the response.
    Args:
        prompt (str): The prompt to send to the LLM.
        model (str): The model to use for the LLM. Defaults to "gpt-4".
    Returns:
        str: The response from the LLM.
    """
    client = OpenAI(
        base_url=os.getenv("LLM_BASE_URL"),
        api_key=os.getenv("LLM_API_KEY"),
    )
    response = client.responses.create(
        model=model,
        input=prompt,
    )
    return response


if __name__ == "__main__":
    print(call_llm("Hello, world!"))
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

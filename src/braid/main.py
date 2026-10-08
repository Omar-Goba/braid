### GLOBAL IMPORTS ###
# None

### LOCAL IMPORTS ###
from llm import call_llm
import state as st


def get_assets() -> dict[str, str]:
    """
    Load assets from files and return them as a dictionary.
    Args:
        None
    Returns:
        dict[str, str]: A dictionary containing the contents of the banner,
                        user prompt, and assistant prompt.
    """
    with open("axl/banner.txt", "r") as f:
        banner = f.read()

    with open("axl/user-ps.txt", "r") as f:
        user_ps1 = f.read()

    with open("axl/assistant-ps.txt", "r") as f:
        assistant_ps1 = f.read()

    return {
        "banner": banner,
        "user_ps1": user_ps1,
        "assistant_ps1": assistant_ps1,
    }


def main() -> int:
    """"""
    ### get the assets ###
    assets = get_assets()
    banner, user_ps1, assistant_ps1 = assets.values()

    ### init the state ###
    state = st.init_state()

    ### print the banner ###
    print(banner)

    ### !!! main loop !!! ###
    while True:
        ### get user input ###
        user_input = input(user_ps1)

        ### check for exit command ###
        if user_input.lower().strip() == "\exit":
            print("Goodbye...")
            break

        ### call the llm ###
        state = call_llm(state, user_input)

        ### print the assistant output ###
        print(assistant_ps1 + state.message.content)

    return 0


if __name__ == "__main__":
    main()
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

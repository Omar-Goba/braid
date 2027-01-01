### ~~~ GLOBAL IMPORTS ~~~ ###
from functools import partial

### ~~~ LOCAL IMPORTS ~~~ ###
from braid.conversation import GenerationConfig, Role, state
from braid.startup import assets, config
from . import input, output, screen
from braid.fp import result


def main() -> None:
    """Preview the terminal with a sample transcript and no model requests."""
    conversation = state.init_state(GenerationConfig(), "")
    for role, text in (
        (Role.USER, "hello"),
        (Role.ASSISTANT, "hi there"),
        (Role.USER, "what do you think of the weather"),
        (Role.ASSISTANT, "its pretty nice outside ngl"),
    ):
        conversation = state.append_message(conversation, text, role)

    loaded = result.bind(config.parse_asset_sources({}), assets.load_assets)
    if not result.is_ok(loaded):
        raise SystemExit(loaded.error.message)
    redraw = partial(
        output.render_frame,
        terminal_assets=loaded.value.terminal_assets,
        cur_state=conversation,
    )
    entered = screen.use_alternate_screen()
    if not result.is_ok(entered):
        raise SystemExit(entered.error.message)
    try:
        while True:
            response = input.read_input(redraw, lambda: False)
            if not result.is_ok(response):
                raise SystemExit(response.error.message)
            if response.value is None or response.value.lower() in ("exit", "quit"):
                break
    finally:
        restored = screen.restore_normal_screen()
        if not result.is_ok(restored):
            raise SystemExit(restored.error.message)


if __name__ == "__main__":
    main()

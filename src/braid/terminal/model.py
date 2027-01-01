### ~~~ GLOBAL IMPORTS ~~~ ###
from collections.abc import Callable
from dataclasses import dataclass


### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPE DEFINITIONS ~~~ ###
TerminalSize = tuple[int, int]
type InterruptConsumer = Callable[[], bool]


@dataclass(frozen=True, slots=True)
class Buffer:
    """Wrapped conversation and prompt rows.

    Attributes:
        virtual_buffer: Full transcript and prompt with top padding.
        content_buffer: Scrollable banner, messages and status.
        user_prompt_buffer: Fixed prompt rows below the transcript.
    """

    virtual_buffer: list[str]
    content_buffer: list[str]
    user_prompt_buffer: list[str]


@dataclass(frozen=True, slots=True)
class Throbber:
    """Animation frames and their playback interval.

    File loading and validation belong to the asset loader; this model only
    carries the resulting immutable values.

    Attributes:
        frames: Nonempty sequence of printable animation frames in playback order.
        interval: Positive delay between frames, measured in milliseconds.
    """

    frames: tuple[str, ...]
    interval: int


@dataclass(frozen=True, slots=True)
class TerminalAssets:
    """Loaded presentation assets used by pure terminal layout.

    Holds content rather than filesystem paths. The renderer interprets styling;
    this model performs no file reads or terminal writes.

    Attributes:
        banner: Banner text displayed before the conversation.
        user_marker: Marker preceding user messages and the editable prompt.
            May contain multiple lines and ANSI styling.
        assistant_marker: Marker preceding assistant replies. May contain multiple
            lines and ANSI styling.
        throbber: Frames and timing used to indicate an active request.
    """

    banner: str
    user_marker: str
    assistant_marker: str
    throbber: Throbber


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

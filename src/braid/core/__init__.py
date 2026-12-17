"""Configuration and error types."""

from .config import Configuration, Model
from .errors import (
    ChatError,
    ChatErrorKind,
    StartupError,
    StartupErrorKind,
    TerminalError,
    TerminalErrorKind,
)

__all__ = [
    "ChatError",
    "ChatErrorKind",
    "Configuration",
    "Model",
    "StartupError",
    "StartupErrorKind",
    "TerminalError",
    "TerminalErrorKind",
]

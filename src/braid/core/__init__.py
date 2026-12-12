"""Immutable conversation models and functional result types."""

from .config import Configuration, Model
from .errors import (
    ChatError,
    ChatErrorKind,
    StartupError,
    StartupErrorKind,
    TerminalError,
    TerminalErrorKind,
    ToolError,
    ToolErrorKind,
)
from .result import Err, Ok, Result
from .state import Message, Role, State, Usage
from .turn import Reply

__all__ = [
    "ChatError",
    "ChatErrorKind",
    "Configuration",
    "Err",
    "Message",
    "Model",
    "Ok",
    "Reply",
    "Result",
    "Role",
    "StartupError",
    "StartupErrorKind",
    "TerminalError",
    "TerminalErrorKind",
    "ToolError",
    "ToolErrorKind",
    "State",
    "Usage",
]

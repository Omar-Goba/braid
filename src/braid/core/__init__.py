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
from .events import Message, Role, ToolCall, ToolCallResult, ConversationEvent
from .result import Err, Ok, Result
from .state import State, Usage
from .turn import Reply

__all__ = [
    "ChatError",
    "ChatErrorKind",
    "Configuration",
    "Err",
    "Model",
    "Ok",
    "Reply",
    "Result",
    "Role",
    "Message",
    "ToolCall",
    "ToolCallResult",
    "ConversationEvent",
    "StartupError",
    "StartupErrorKind",
    "TerminalError",
    "TerminalErrorKind",
    "ToolError",
    "ToolErrorKind",
    "State",
    "Usage",
]

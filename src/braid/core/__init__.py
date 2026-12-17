"""Shared error types."""

from .errors import (
    StartupError,
    StartupErrorKind,
    TerminalError,
    TerminalErrorKind,
)

__all__ = [
    "StartupError",
    "StartupErrorKind",
    "TerminalError",
    "TerminalErrorKind",
]

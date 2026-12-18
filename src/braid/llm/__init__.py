"""Model provider protocol and requests."""

### ~~~ NAMESPACES ~~~ ###
from . import errors, protocol, request

### ~~~ TYPES ~~~ ###
from .errors import LLMError, LLMErrorKind

__all__ = ["LLMError", "LLMErrorKind", "errors", "protocol", "request"]

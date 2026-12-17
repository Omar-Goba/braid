### ~~~ NAMESPACES ~~~ ###
from . import result, trampoline

### ~~~ TYPES ~~~ ###
from .result import Ok, Err, Result
from .trampoline import Done, Bounce, Step

__all__ = [
    "result",
    "trampoline",
    "Ok",
    "Err",
    "Result",
    "Done",
    "Bounce",
    "Step",
]

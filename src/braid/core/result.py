### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from typing import Callable

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Success[T]:
    value: T


@dataclass(frozen=True, slots=True)
class Failure[E]:
    error: E


type Result[T, E] = Success[T] | Failure[E]


### ~~~ FUNCTIONS ~~~ ###
def map[T, E, U](
    result: Result[T, E],
    func: Callable[[T], U],
) -> Result[U, E]:
    """
    this is the map function which applies a function onto my result IF it is a sucess
    type, otherwise it propegates the failure as is.
    Args:
        result (Result[T, E]): the current result object
        func (Callable[[T], U]): the method to be applied
    Return:
        new result (Result[U, E]): the new result object
    """
    if isinstance(result, Success):
        return Success(func(result.value))
    return result


def bind[T, E, U](
    result: Result[T, E],
    func: Callable[[T], Result[U, E]],
) -> Result[U, E]:
    """
    this is the bind function which calls a function that already returns our result
    type without nesting it.
    Args:
        result (Result[T, E]): the current result object
        func (Callable[[T], Result[U, E]]): the method to be applied
    Return:
        new result (Result[U, E]): the new result object
    """
    ### base case if failure ###
    if isinstance(result, Failure):
        return result

    ### unpack ###
    value: T = result.value

    ### call and return as is ###
    new_result = func(value)

    return new_result


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from typing import Callable, TypeIs

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T


@dataclass(frozen=True, slots=True)
class Err[E]:
    error: E


type Result[T, E] = Ok[T] | Err[E]


### ~~~ FUNCTION DEFINITION ~~~ ###
def map[T, U, E](
    result: Result[T, E],
    func: Callable[[T], U],
) -> Result[U, E]:
    if isinstance(result, Ok):
        return Ok(func(result.value))
    else:
        return result


def bind[T, U, E](
    result: Result[T, E],
    func: Callable[[T], Result[U, E]],
) -> Result[U, E]:
    if isinstance(result, Ok):
        return func(result.value)
    else:
        return result


def is_ok[T, E](result: Result[T, E]) -> TypeIs[Ok[T]]:
    return isinstance(result, Ok)


def traverse[T, U, E](
    values: list[T],
    func: Callable[[T], Result[U, E]],
) -> Result[list[U], E]:
    """"""
    ### init an empty collection of results ###
    results: list[U] = []

    ### loop thro the results ###
    for value in values:
        ## apply the function ##
        result = func(value)
        ## check if the result is an error ##
        if not is_ok(result):
            return result
        ## append the value to the results ##
        results.append(result.value)

    ### return the results ###
    return Ok(results)


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

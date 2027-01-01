### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from typing import Callable, TypeIs, TypeVar, Generic

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
T_co = TypeVar("T_co", covariant=True)
E_co = TypeVar("E_co", covariant=True)


@dataclass(frozen=True, slots=True)
class Ok(Generic[T_co]):
    value: T_co


@dataclass(frozen=True, slots=True)
class Err(Generic[E_co]):
    error: E_co


type Result[T, E] = Ok[T] | Err[E]


### ~~~ FUNCTION DEFINITION ~~~ ###
def map[T, U, E](
    result: Result[T, E],
    func: Callable[[T], U],
) -> Result[U, E]:
    """
    Applies a function to the value of an Ok result, returning a new Ok result with the
    transformed value. If the result is an Err, it returns the Err unchanged.
    Args:
        result (Result[T, E]): The input result, which can be either Ok or Err.
        func (Callable[[T], U]): A function that takes a value of type T and returns a
            value of type U.
    Returns:
        Result[U, E]: A new result, which is Ok with the transformed value if the input
            was Ok, or the original Err if the input was Err.
    Note:
        use when the function you want to apply does NOT return a result
    """
    if isinstance(result, Ok):
        return Ok(func(result.value))
    else:
        return result


def bind[T, U, E](
    result: Result[T, E],
    func: Callable[[T], Result[U, E]],
) -> Result[U, E]:
    """
    Applies a function that returns a Result to the value of an Ok result, returning the
    new Result. If the result is an Err, it returns the Err unchanged.
    Args:
        result (Result[T, E]): The input result, which can be either Ok or Err.
        func (Callable[[T], Result[U, E]]): A function that takes a value of type T and
            returns a Result of type U or an error of type E.
    Returns:
        Result[U, E]: A new result, which is the result of applying the function if the
            input was Ok, or the original Err if the input was Err.
    Note:
        Use when the function you want to apply returns a result
    """
    if isinstance(result, Ok):
        return func(result.value)
    else:
        return result


def fold[T, U, E](
    result: Result[T, E],
    on_ok: Callable[[T], U],
    on_err: Callable[[E], U],
) -> U:
    """
    Applies one of two functions to a Result, depending on whether it is Ok or Err.
    Args:
        result: The Result to fold.
        on_ok: A function to apply if the Result is Ok.
        on_err: A function to apply if the Result is Err.
    Returns:
        The result of applying the appropriate function to the Result's value or error.
    Note:
        This function is useful for handling both success and error cases in a single
        expression, allowing for more concise and readable code.
    """
    if is_ok(result):
        return on_ok(result.value)
    return on_err(result.error)


def then[T, U, E, F](
    first: Result[T, E],
    second: Result[U, F],
) -> Result[U, E | F]:
    """Return the first failure or the second result.

    Both inputs have already been evaluated. Their order determines which
    failure wins when both operations fail.

    Args:
        first: Result whose error takes priority. Its success value is discarded.
        second: Result to preserve when the first operation succeeded.

    Returns:
        The first result if it failed, otherwise the second result unchanged.
    """
    if not is_ok(first):
        return first
    if not is_ok(second):
        return second

    return second


def is_ok[T, E](result: Result[T, E]) -> TypeIs[Ok[T]]:
    """
    Checks if the given result is an Ok result.
    Args:
        result (Result[T, E]): The input result, which can be either Ok or Err.
    Returns:
        TypeIs[Ok[T]]: True if the result is an Ok, False otherwise.
    """
    return isinstance(result, Ok)


def traverse[T, U, E](
    values: list[T],
    func: Callable[[T], Result[U, E]],
) -> Result[list[U], E]:
    """
    Applies a function that returns a Result to each value in a list, collecting the
    results into a new list. If any application of the function returns an Err, the
    traversal stops and the Err is returned.
    Args:
        values (list[T]): A list of input values of type T.
        func (Callable[[T], Result[U, E]]): A function that takes a value of type T and
            returns a Result of type U or an error of type E.
    Returns:
        Result[list[U], E]: A new result, which is Ok with a list of transformed values
            if all applications of the function were Ok, or the first Err encountered.
    """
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


def unwrap_or[T, E](result: Result[T, E], default: T) -> T:
    """
    Returns the value of an Ok result or a default value if the result is an Err.
    Args:
        result (Result[T, E]): The input result, which can be either Ok or Err.
        default (T): The default value to return if the result is an Err.
    Returns:
        T: The value of the Ok result if it is Ok, or the default value if it is an Err.
    """
    if is_ok(result):
        return result.value
    return default


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

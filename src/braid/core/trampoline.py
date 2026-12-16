### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from typing import Callable

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
### recursive algebraic data type ###
@dataclass(frozen=True, slots=True)
class Done[T]:
    value: T


@dataclass(frozen=True, slots=True)
class Bounce[T]:
    thunk: Callable[[], Step[T]]


type Step[T] = Done[T] | Bounce[T]


### ~~~ FUNCTION DEFINITION ~~~ ###
def run[T](step: Step[T]) -> T:
    """
    Runs a trampoline to evaluate a recursive computation represented by the Step type.
    The idea here is to do tail recursion without blowing the stack. The function takes
    a Step, which can be either a Done or a Bounce. If it's a Bounce, it will keep
    calling the thunk until it reaches a Done, at which point it will return the final
    result.
    Args:
        step (Step[T]): The initial Step to evaluate, which can be either a Done or a
            Bounce.
    Returns:
        T: The final result of the computation, extracted from the Done step.
    Note:
        We return the value of the Done step, which is the final result of the
        computation. The Bounce has fullfilled its purpose of allowing us to avoid stack
        overflow by deferring the computation. Thus, we can safely ignore the Bounce and
        return the value of the Done.
    """
    ### iteratively go thro the bounce and call it ###
    while isinstance(step, Bounce):
        step = step.thunk()

    ### return the value of the Done ###
    return step.value


def map[T, U](
    step: Step[T],
    func: Callable[[T], U],
) -> Step[U]:
    """
    Applies a function to the value of a Done step, returning a new Done step with the
    transformed value. If the step is a Bounce, it returns a new Bounce that will
    apply the function to the result of the Bounce when it is eventually evaluated.
    Args:
        step (Step[T]): The input step, which can be either Done or Bounce.
        func (Callable[[T], U]): A function that takes a value of type T and returns a
            value of type U.
    Returns:
        Step[U]: A new step, which is Done with the transformed value if the input was
            Done, or a new Bounce that will apply the function to the result of the
            Bounce if the input was Bounce.
    """
    ### this is the base case ###
    if isinstance(step, Done):
        return Done(func(step.value))

    ### otherwise call the func on the bounce return value ###
    return Bounce(
        lambda: map(
            step.thunk(),
            func,
        ),
    )


def bind[T, U](
    step: Step[T],
    func: Callable[[T], Step[U]],
) -> Step[U]:
    """
    Applies a function that returns a Step to the value of a Done step, returning the
    resulting Step. If the step is a Bounce, it returns a new Bounce that will apply
    the function to the result of the Bounce when it is eventually evaluated.
    Args:
        step (Step[T]): The input step, which can be either Done or Bounce.
        func (Callable[[T], Step[U]]): A function that takes a value of type T and
            returns a Step of type U.
    Returns:
        Step[U]: The resulting Step after applying the function to the value of the
            Done step, or a new Bounce that will apply the function to the result of
            the Bounce if the input was Bounce.
    Note:
        There is a know limitiation of this function, where it still grows linearly with
        the number of binds.
    """
    ### base case as usual ###
    if isinstance(step, Done):
        return func(step.value)

    ### the recurssive call baby ###
    return Bounce(lambda: bind(step.thunk(), func))

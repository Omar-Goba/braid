### ~~~ GLOBAL IMPORTS ~~~ ###
from dataclasses import dataclass
from typing import Callable

### ~~~ LOCAL IMPORTS ~~~ ###
# None


### ~~~ TYPES DEFINITION ~~~ ###
@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T

    def map[U](self, func: Callable[[T], U]) -> Ok[U]:
        return Ok(func(self.value))

    def bind[U, E](self, func: Callable[[T], Result[U, E]]) -> Result[U, E]:
        return func(self.value)


@dataclass(frozen=True, slots=True)
class Err[E]:
    error: E

    def map[T, U](self, func: Callable[[T], U]) -> Err[E]:
        return self

    def bind[T, U](self, func: Callable[[T], Result[U, E]]) -> Err[E]:
        return self


type Result[T, E] = Ok[T] | Err[E]


if __name__ == "__main__":
    ...
#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/

from collections.abc import Callable
from typing import Any, TypeVar, cast

from fastapi import Request

T = TypeVar("T")
Factory = Callable[["Container"], Any]


class Container:
    def __init__(self) -> None:
        self._factories: dict[type[Any], Factory] = {}
        self._instances: dict[type[Any], Any] = {}

    def register(self, key: type[T], factory: Callable[["Container"], T]) -> None:
        self._factories[key] = factory
        self._instances.pop(key, None)

    def register_instance(self, key: type[T], instance: T) -> None:
        self._instances[key] = instance

    def has(self, key: type[Any]) -> bool:
        return key in self._instances or key in self._factories

    def resolve(self, key: type[T]) -> T:
        if key in self._instances:
            return cast(T, self._instances[key])
        factory = self._factories.get(key)
        if factory is None:
            raise LookupError(f"No provider registered for {key.__name__}")
        instance = factory(self)
        self._instances[key] = instance
        return cast(T, instance)


def provide(key: type[T]) -> Callable[[Request], T]:
    def dependency(request: Request) -> T:
        container: Container = request.app.state.container
        return container.resolve(key)

    dependency.__name__ = f"provide_{key.__name__}"
    return dependency

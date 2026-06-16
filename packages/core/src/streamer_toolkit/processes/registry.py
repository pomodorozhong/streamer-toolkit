from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypeVar

from streamer_toolkit.processes.base import ProcessSpec

F = TypeVar("F", bound=Callable[..., object])


class ProcessRegistry:
    def __init__(self) -> None:
        self._processes: dict[str, ProcessSpec] = {}

    def register(self, spec: ProcessSpec) -> None:
        if spec.module_id in self._processes:
            raise ValueError(f"Process already registered: {spec.module_id}")
        self._processes[spec.module_id] = spec

    def get(self, module_id: str) -> ProcessSpec:
        if module_id not in self._processes:
            raise KeyError(f"Unknown process: {module_id}")
        return self._processes[module_id]

    def unregister(self, module_id: str) -> None:
        self._processes.pop(module_id, None)

    def all_publishers(self) -> list[ProcessSpec]:
        return sorted(
            (spec for spec in self._processes.values() if spec.kind == "publisher"),
            key=lambda spec: spec.module_id,
        )

    def all_subscribers(self) -> list[ProcessSpec]:
        return sorted(
            (spec for spec in self._processes.values() if spec.kind == "subscriber"),
            key=lambda spec: spec.module_id,
        )

    def all_processes(self) -> list[ProcessSpec]:
        return sorted(self._processes.values(), key=lambda spec: spec.module_id)

    def resolve(self, module_ids: Iterable[str]) -> list[ProcessSpec]:
        return [self.get(module_id) for module_id in module_ids]

    def clear(self) -> None:
        self._processes.clear()


registry = ProcessRegistry()


def register_publisher(
    module_id: str,
    exchange: str,
    description: str,
    *,
    config_schema: type | None = None,
) -> Callable[[F], F]:
    def decorator(func: F) -> F:
        registry.register(
            ProcessSpec(
                module_id=module_id,
                module=func.__module__,
                description=description,
                kind="publisher",
                exchange=exchange,
                config_schema=config_schema,
            )
        )
        return func

    return decorator


def register_subscriber(
    module_id: str,
    exchange: str,
    queue: str,
    description: str,
    *,
    config_schema: type | None = None,
) -> Callable[[F], F]:
    def decorator(func: F) -> F:
        registry.register(
            ProcessSpec(
                module_id=module_id,
                module=func.__module__,
                description=description,
                kind="subscriber",
                exchange=exchange,
                queue=queue,
                config_schema=config_schema,
            )
        )
        return func

    return decorator

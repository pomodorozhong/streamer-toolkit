from __future__ import annotations

import importlib
import importlib.metadata
import sys

PROCESS_GROUPS = {
    "publisher": "streamer_toolkit.publishers",
    "subscriber": "streamer_toolkit.subscribers",
}

DASHBOARD_GROUP = "streamer_toolkit.dashboard"


def _entry_points(group: str):
    try:
        return importlib.metadata.entry_points(group=group)
    except TypeError:
        return importlib.metadata.entry_points().get(group, [])


def invalidate_plugin_caches() -> None:
    importlib.invalidate_caches()
    invalidate = getattr(importlib.metadata, "invalidate_caches", None)
    if invalidate is not None:
        invalidate()


def discover_processes() -> None:
    for group in PROCESS_GROUPS.values():
        for entry_point in _entry_points(group):
            importlib.import_module(entry_point.module)


def discover_dashboard_extensions() -> None:
    from streamer_toolkit.dashboard.registry import dashboard_registry

    for entry_point in _entry_points(DASHBOARD_GROUP):
        factory = entry_point.load()
        extension = factory() if callable(factory) else factory
        if dashboard_registry.get(extension.module_id) is not None:
            continue
        dashboard_registry.register(extension)
        importlib.import_module(entry_point.module)


def discover_all() -> None:
    discover_processes()
    discover_dashboard_extensions()


def discover_incremental() -> list[str]:
    """Register only newly installed entry points. Returns new module IDs."""
    from streamer_toolkit.dashboard.registry import dashboard_registry
    from streamer_toolkit.processes.registry import registry

    invalidate_plugin_caches()
    new_module_ids: list[str] = []

    for group in PROCESS_GROUPS.values():
        for entry_point in _entry_points(group):
            module_id = entry_point.name
            if module_id in registry._processes:
                continue
            if entry_point.module in sys.modules:
                importlib.reload(sys.modules[entry_point.module])
            else:
                importlib.import_module(entry_point.module)
            if module_id in registry._processes:
                new_module_ids.append(module_id)

    for entry_point in _entry_points(DASHBOARD_GROUP):
        factory = entry_point.load()
        extension = factory() if callable(factory) else factory
        if dashboard_registry.get(extension.module_id) is not None:
            continue
        dashboard_registry.register(extension)
        if entry_point.module in sys.modules:
            importlib.reload(sys.modules[entry_point.module])
        else:
            importlib.import_module(entry_point.module)
        if extension.module_id not in new_module_ids:
            new_module_ids.append(extension.module_id)

    return new_module_ids


def unregister_modules(module_ids: list[str]) -> None:
    from streamer_toolkit.dashboard.registry import dashboard_registry
    from streamer_toolkit.processes.registry import registry

    for module_id in module_ids:
        registry.unregister(module_id)
        dashboard_registry.unregister(module_id)


def rediscover_all() -> list[str]:
    """Backward-compatible refresh used after package install/remove."""
    return discover_incremental()

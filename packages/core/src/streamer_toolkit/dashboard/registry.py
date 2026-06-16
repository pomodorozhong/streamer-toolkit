from __future__ import annotations

from streamer_toolkit.sdk.dashboard import DashboardExtension


class DashboardRegistry:
    def __init__(self) -> None:
        self._extensions: dict[str, DashboardExtension] = {}

    def register(self, extension: DashboardExtension) -> None:
        if extension.module_id in self._extensions:
            raise ValueError(f"Dashboard extension already registered: {extension.module_id}")
        self._extensions[extension.module_id] = extension

    def get(self, module_id: str) -> DashboardExtension | None:
        return self._extensions.get(module_id)

    def unregister(self, module_id: str) -> None:
        self._extensions.pop(module_id, None)

    def all(self) -> list[DashboardExtension]:
        return sorted(self._extensions.values(), key=lambda ext: ext.module_id)

    def all_nav_items(self) -> list:
        items = []
        for ext in self.all():
            items.extend(ext.nav_items())
        return items

    def clear(self) -> None:
        self._extensions.clear()


dashboard_registry = DashboardRegistry()

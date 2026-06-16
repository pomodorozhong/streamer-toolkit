from __future__ import annotations

from dataclasses import dataclass

from streamer_toolkit.dashboard.registry import dashboard_registry
from streamer_toolkit.processes.registry import registry
from streamer_toolkit.sdk.dashboard import uses_custom_config_ui


@dataclass(frozen=True)
class ModuleInfo:
    module_id: str
    title: str
    description: str
    kind: str | None
    has_process: bool
    custom_ui: bool

    @property
    def settings_path(self) -> str:
        if self.custom_ui:
            return f"/admin/m/{self.module_id}/"
        return f"/admin/modules/{self.module_id}/settings"


def list_modules() -> list[ModuleInfo]:
    modules: dict[str, ModuleInfo] = {}

    for spec in registry.all_processes():
        ext = dashboard_registry.get(spec.module_id)
        modules[spec.module_id] = ModuleInfo(
            module_id=spec.module_id,
            title=ext.title if ext else spec.module_id.replace("_", " ").title(),
            description=ext.description if ext else spec.description,
            kind=spec.kind,
            has_process=True,
            custom_ui=uses_custom_config_ui(ext) if ext else False,
        )

    for ext in dashboard_registry.all():
        if ext.module_id in modules:
            existing = modules[ext.module_id]
            modules[ext.module_id] = ModuleInfo(
                module_id=existing.module_id,
                title=ext.title,
                description=ext.description,
                kind=existing.kind,
                has_process=existing.has_process,
                custom_ui=uses_custom_config_ui(ext),
            )
            continue
        modules[ext.module_id] = ModuleInfo(
            module_id=ext.module_id,
            title=ext.title,
            description=ext.description,
            kind="tool",
            has_process=False,
            custom_ui=uses_custom_config_ui(ext),
        )

    return sorted(modules.values(), key=lambda item: item.module_id)


def get_module(module_id: str) -> ModuleInfo | None:
    for module in list_modules():
        if module.module_id == module_id:
            return module
    return None

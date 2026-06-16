from __future__ import annotations

from fastapi import FastAPI

from streamer_toolkit.dashboard.registry import dashboard_registry
from streamer_toolkit.plugins.discovery import discover_incremental

_app: FastAPI | None = None
_mounted_dashboard_ids: set[str] = set()


def set_app(app: FastAPI) -> None:
    global _app
    _app = app
    app.state.mounted_dashboard_ids = _mounted_dashboard_ids


def get_app() -> FastAPI | None:
    return _app


def mount_dashboard_routes(app: FastAPI, *, module_ids: set[str] | None = None) -> list[str]:
    mounted = getattr(app.state, "mounted_dashboard_ids", _mounted_dashboard_ids)
    newly_mounted: list[str] = []

    for ext in dashboard_registry.all():
        if module_ids is not None and ext.module_id not in module_ids:
            continue
        if ext.module_id in mounted:
            continue
        if admin_router := ext.mount_admin():
            app.include_router(admin_router, prefix=f"/admin/m/{ext.module_id}")
        if api_router := ext.mount_api():
            app.include_router(api_router, prefix=f"/api/m/{ext.module_id}")
        mounted.add(ext.module_id)
        newly_mounted.append(ext.module_id)

    app.state.mounted_dashboard_ids = mounted
    return newly_mounted


def refresh_modules() -> dict:
    new_module_ids = discover_incremental()
    mounted: list[str] = []
    app = get_app()
    if app is not None and new_module_ids:
        mounted = mount_dashboard_routes(app, module_ids=set(new_module_ids))
    return {"new_module_ids": new_module_ids, "mounted_dashboard_ids": mounted}


def mount_all_dashboard_routes(app: FastAPI) -> None:
    mount_dashboard_routes(app)

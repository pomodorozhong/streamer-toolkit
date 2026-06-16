from __future__ import annotations

import json
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from typing import Literal

from streamer_toolkit.dashboard.package_manager import (
    InstalledPackage,
    PackageManagerError,
    install_from_github,
    install_from_pypi,
    list_installed_packages,
    remove_package,
)
from streamer_toolkit.dashboard.render import build_shell_context, core_templates
from streamer_toolkit.dashboard.runtime import mount_all_dashboard_routes, set_app
from streamer_toolkit.plugins.discovery import discover_all
from streamer_toolkit.processes.registry import registry as process_registry
from streamer_toolkit.sdk.config_store import get_config_store
from streamer_toolkit.sdk.modules import get_module, list_modules


class EnableBody(BaseModel):
    enabled: bool


class InstallPackageBody(BaseModel):
    source: Literal["github", "pypi"]
    repo: str | None = None
    ref: str | None = None
    package: str | None = None


def _static_dir() -> Path:
    from importlib.resources import files

    return Path(files("streamer_toolkit.dashboard")) / "static"


def _package_to_dict(package: InstalledPackage) -> dict:
    return {
        "name": package.name,
        "source": package.source,
        "removable": package.removable,
        "module_ids": package.module_ids,
        "git_url": package.git_url,
        "git_ref": package.git_ref,
    }


def create_app() -> FastAPI:
    discover_all()

    app = FastAPI(title="Streamer Toolkit Dashboard", docs_url="/api/docs")
    set_app(app)
    templates = core_templates()
    config_store = get_config_store()

    static_dir = _static_dir()
    if static_dir.is_dir():
        app.mount("/admin/static", StaticFiles(directory=str(static_dir)), name="admin-static")

    @app.get("/")
    def root() -> RedirectResponse:
        return RedirectResponse(url="/admin", status_code=302)

    @app.get("/admin", response_class=HTMLResponse)
    def admin_home(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "home.html", build_shell_context(request, active="home"))

    @app.get("/admin/modules", response_class=HTMLResponse)
    def admin_modules(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request, "modules.html", build_shell_context(request, active="modules"))

    @app.get("/admin/modules/manage", response_class=HTMLResponse)
    def admin_manage_modules(request: Request) -> HTMLResponse:
        ctx = build_shell_context(request, active="manage")
        ctx["packages"] = [_package_to_dict(pkg) for pkg in list_installed_packages()]
        return templates.TemplateResponse(request, "manage_modules.html", ctx)

    @app.get("/admin/modules/{module_id}/settings", response_class=HTMLResponse)
    def module_settings(request: Request, module_id: str) -> HTMLResponse:
        if module_id == "manage":
            return RedirectResponse(url="/admin/modules/manage", status_code=302)

        info = get_module(module_id)
        if info is None:
            raise HTTPException(status_code=404, detail=f"Unknown module: {module_id}")
        if info.custom_ui:
            return RedirectResponse(url=f"/admin/m/{module_id}/", status_code=302)

        ctx = build_shell_context(request, active=f"module-{module_id}")
        ctx["module_id"] = module_id
        ctx["module_title"] = info.title
        config = config_store.get_module_config(module_id)
        ctx["config_json"] = json.dumps(config, indent=2)
        return templates.TemplateResponse(request, "generic_settings.html", ctx)

    @app.get("/api/modules")
    def api_list_modules() -> list[dict]:
        return [
            {
                "id": info.module_id,
                "title": info.title,
                "description": info.description,
                "kind": info.kind,
                "enabled": config_store.is_enabled(info.module_id),
                "custom_ui": info.custom_ui,
            }
            for info in list_modules()
        ]

    @app.get("/api/packages")
    def api_list_packages() -> list[dict]:
        return [_package_to_dict(pkg) for pkg in list_installed_packages()]

    @app.post("/api/packages/install")
    def api_install_package(payload: InstallPackageBody) -> dict:
        try:
            if payload.source == "github":
                if not payload.repo:
                    raise HTTPException(status_code=400, detail="repo is required for GitHub installs")
                package = install_from_github(payload.repo, payload.ref)
            else:
                if not payload.package:
                    raise HTTPException(status_code=400, detail="package is required for PyPI installs")
                package = install_from_pypi(payload.package)
        except PackageManagerError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return {
            "package": _package_to_dict(package),
            "module_ids": package.module_ids,
            "message": f"Installed {package.name}.",
        }

    @app.delete("/api/packages/{package_name}")
    def api_remove_package(package_name: str) -> dict:
        try:
            module_ids = remove_package(package_name)
        except PackageManagerError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return {
            "package": package_name,
            "removed_module_ids": module_ids,
            "message": f"Removed {package_name}.",
        }

    @app.get("/api/config/{module_id}")
    def api_get_config(module_id: str) -> dict:
        if get_module(module_id) is None:
            raise HTTPException(status_code=404, detail=f"Unknown module: {module_id}")
        return {
            "module_id": module_id,
            "enabled": config_store.is_enabled(module_id),
            "config": config_store.get_module_config(module_id),
        }

    @app.put("/api/config/{module_id}")
    def api_put_config(module_id: str, payload: dict = Body(...)) -> dict:
        if get_module(module_id) is None:
            raise HTTPException(status_code=404, detail=f"Unknown module: {module_id}")
        config = payload.get("config", payload)
        if not isinstance(config, dict):
            raise HTTPException(status_code=400, detail="config must be an object")

        spec = None
        try:
            spec = process_registry.get(module_id)
        except KeyError:
            pass
        if spec and spec.config_schema:
            try:
                validated = spec.config_schema.model_validate(config)
                config = validated.model_dump(mode="json")
            except ValidationError as exc:
                raise HTTPException(status_code=400, detail=exc.errors()) from exc

        updated = config_store.update_module_config(module_id, config)
        return {"module_id": module_id, "config": updated}

    @app.post("/api/modules/{module_id}/enable")
    def api_enable_module(module_id: str, payload: EnableBody) -> dict:
        if get_module(module_id) is None:
            raise HTTPException(status_code=404, detail=f"Unknown module: {module_id}")
        config_store.set_enabled(module_id, payload.enabled)
        return {"module_id": module_id, "enabled": payload.enabled}

    mount_all_dashboard_routes(app)

    return app

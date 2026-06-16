from __future__ import annotations

import importlib.resources
from pathlib import Path

from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from streamer_toolkit.dashboard.registry import dashboard_registry
from streamer_toolkit.sdk.config_store import get_config_store
from streamer_toolkit.sdk.modules import list_modules


def core_templates_dir() -> Path:
    return Path(importlib.resources.files("streamer_toolkit.dashboard")) / "templates"


def core_templates() -> Jinja2Templates:
    return Jinja2Templates(directory=str(core_templates_dir()))


def module_templates(module_template_dir: Path) -> Jinja2Templates:
    return Jinja2Templates(directory=[str(core_templates_dir()), str(module_template_dir)])


def build_shell_context(request: Request, active: str = "") -> dict:
    config_store = get_config_store()
    modules = []
    for info in list_modules():
        modules.append(
            {
                "id": info.module_id,
                "title": info.title,
                "description": info.description,
                "kind": info.kind,
                "enabled": config_store.is_enabled(info.module_id),
                "custom_ui": info.custom_ui,
                "settings_path": info.settings_path,
            }
        )
    return {
        "request": request,
        "active": active,
        "modules": modules,
        "nav_items": dashboard_registry.all_nav_items(),
        "manifest_path": str(config_store.path),
    }


def render_module_page(
    request: Request,
    *,
    module_id: str,
    template_name: str,
    module_template_dir: Path,
    page_context: dict | None = None,
) -> HTMLResponse:
    templates = module_templates(module_template_dir)
    context = build_shell_context(request, active=f"module-{module_id}")
    if page_context:
        context.update(page_context)
    return templates.TemplateResponse(request, template_name, context)

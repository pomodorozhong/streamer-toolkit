from __future__ import annotations

import importlib.resources
from pathlib import Path

from fastapi import APIRouter, Request

from st_demo_wizard.config import DemoWizardConfig
from streamer_toolkit.dashboard.render import render_module_page
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "tool_demo_wizard"

admin_router = APIRouter()


def _templates_dir() -> Path:
    return Path(importlib.resources.files("st_demo_wizard.dashboard")) / "templates"


@admin_router.get("/")
def wizard_home(request: Request):
    store = get_config_store()
    cfg = store.get_typed(MODULE_ID, DemoWizardConfig)
    return render_module_page(
        request,
        module_id=MODULE_ID,
        template_name="wizard.html",
        module_template_dir=_templates_dir(),
        page_context={
            "module_id": MODULE_ID,
            "cfg": cfg,
            "enabled": store.is_enabled(MODULE_ID),
        },
    )

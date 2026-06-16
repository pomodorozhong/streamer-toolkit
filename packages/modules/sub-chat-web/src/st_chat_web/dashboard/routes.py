from __future__ import annotations

import importlib.resources
from pathlib import Path

from fastapi import APIRouter, Request

from st_chat_web.config import ChatWebConfig
from streamer_toolkit.dashboard.render import render_module_page
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "sub_chat_web"

admin_router = APIRouter()


def _templates_dir() -> Path:
    return Path(importlib.resources.files("st_chat_web.dashboard")) / "templates"


@admin_router.get("/")
def settings_page(request: Request):
    store = get_config_store()
    cfg = store.get_typed(MODULE_ID, ChatWebConfig)
    return render_module_page(
        request,
        module_id=MODULE_ID,
        template_name="settings.html",
        module_template_dir=_templates_dir(),
        page_context={
            "module_id": MODULE_ID,
            "cfg": cfg,
            "enabled": store.is_enabled(MODULE_ID),
            "viewer_url": f"http://{cfg.host}:{cfg.port}/",
        },
    )

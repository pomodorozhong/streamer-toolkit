from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from st_chat_web.config import ChatWebConfig
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "sub_chat_web"

api_router = APIRouter()


class SaveSettingsRequest(BaseModel):
    host: str = Field(default="127.0.0.1")
    port: int = Field(ge=1, le=65535)
    max_history: int = Field(ge=50, le=5000)
    accent_color: str = Field(default="#9147ff")


@api_router.get("/config")
def get_config() -> dict:
    store = get_config_store()
    cfg = store.get_typed(MODULE_ID, ChatWebConfig)
    return {
        "module_id": MODULE_ID,
        "enabled": store.is_enabled(MODULE_ID),
        "config": cfg.model_dump(),
        "viewer_url": f"http://{cfg.host}:{cfg.port}/",
    }


@api_router.post("/save")
def save_settings(body: SaveSettingsRequest) -> dict:
    store = get_config_store()
    validated = ChatWebConfig.model_validate(body.model_dump())
    updated = store.update_module_config(MODULE_ID, validated.model_dump())
    cfg = ChatWebConfig.model_validate(updated)
    return {
        "module_id": MODULE_ID,
        "config": updated,
        "viewer_url": f"http://{cfg.host}:{cfg.port}/",
        "restart_required": True,
    }

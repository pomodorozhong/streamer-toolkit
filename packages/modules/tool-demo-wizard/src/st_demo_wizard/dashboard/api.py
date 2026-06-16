from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from st_demo_wizard.config import DemoWizardConfig
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "tool_demo_wizard"

api_router = APIRouter()


class KeywordSuggestResponse(BaseModel):
    suggestions: list[str]


class SaveWizardRequest(BaseModel):
    alert_name: str = Field(min_length=1, max_length=80)
    keywords: list[str] = Field(min_length=1)
    min_message_length: int = Field(ge=1, le=500)
    notify_sound: bool = True
    webhook_url: str = ""

    @field_validator("keywords", mode="before")
    @classmethod
    def split_keywords(cls, value):
        if isinstance(value, str):
            return [part.strip() for part in value.split(",") if part.strip()]
        return value


class PreviewResponse(BaseModel):
    would_trigger: bool
    reason: str


@api_router.get("/keywords/suggest", response_model=KeywordSuggestResponse)
def suggest_keywords() -> KeywordSuggestResponse:
    return KeywordSuggestResponse(
        suggestions=["pog", "hype", "raid", "clip", "lurk", "gg"]
    )


@api_router.post("/preview", response_model=PreviewResponse)
def preview_message(body: dict) -> PreviewResponse:
    message = str(body.get("message", "")).strip()
    cfg = get_config_store().get_typed(MODULE_ID, DemoWizardConfig)

    if len(message) < cfg.min_message_length:
        return PreviewResponse(would_trigger=False, reason="Message too short")

    lower = message.lower()
    matched = [kw for kw in cfg.keywords if kw.lower() in lower]
    if matched:
        return PreviewResponse(
            would_trigger=True,
            reason=f"Matched keywords: {', '.join(matched)}",
        )
    return PreviewResponse(would_trigger=False, reason="No keyword match")


@api_router.post("/save")
def save_wizard(body: SaveWizardRequest) -> dict:
    store = get_config_store()
    validated = DemoWizardConfig.model_validate(body.model_dump())
    updated = store.update_module_config(MODULE_ID, validated.model_dump())
    return {"module_id": MODULE_ID, "config": updated}


@api_router.get("/config")
def get_config() -> dict:
    store = get_config_store()
    return {
        "module_id": MODULE_ID,
        "enabled": store.is_enabled(MODULE_ID),
        "config": store.get_typed(MODULE_ID, DemoWizardConfig).model_dump(),
    }

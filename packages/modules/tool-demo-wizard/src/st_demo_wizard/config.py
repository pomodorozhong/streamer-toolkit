from __future__ import annotations

from pydantic import Field

from streamer_toolkit.sdk.config import BaseModuleConfig


class DemoWizardConfig(BaseModuleConfig):
    alert_name: str = Field(default="My alerts", description="Display name for this alert profile")
    keywords: list[str] = Field(default_factory=lambda: ["pog"], description="Trigger keywords")
    min_message_length: int = Field(default=1, ge=1, le=500)
    notify_sound: bool = Field(default=True)
    webhook_url: str = Field(default="", description="Optional Discord webhook URL")

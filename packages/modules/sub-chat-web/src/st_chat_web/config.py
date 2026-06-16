from pydantic import Field

from streamer_toolkit.sdk.config import BaseModuleConfig


class ChatWebConfig(BaseModuleConfig):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8080, ge=1, le=65535)
    max_history: int = Field(default=500, ge=50, le=5000)
    accent_color: str = Field(default="#9147ff", description="UI accent color (hex)")
    page_title: str = Field(default="Live Chat", min_length=1, max_length=80)
    empty_state_text: str = Field(default="Waiting for messages...", min_length=1, max_length=160)
    panel_color: str = Field(default="#18181b", description="Chat panel color (hex)")
    username_color: str = Field(default="#bf94ff", description="Username text color (hex)")
    background_color: str = Field(default="#0e0e10", description="Page background color (hex)")
    font_scale: float = Field(default=1.0, ge=0.85, le=1.4)
    show_timestamps: bool = Field(default=True)

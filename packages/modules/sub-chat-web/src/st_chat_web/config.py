from pydantic import Field

from streamer_toolkit.sdk.config import BaseModuleConfig


class ChatWebConfig(BaseModuleConfig):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8080, ge=1, le=65535)
    max_history: int = Field(default=500, ge=50, le=5000)
    accent_color: str = Field(default="#9147ff", description="UI accent color (hex)")

from pydantic import Field

from streamer_toolkit.sdk.config import BaseModuleConfig


class TwitchChatConfig(BaseModuleConfig):
    twitch_channel: str = Field(default="", description="Twitch channel name (no #)")

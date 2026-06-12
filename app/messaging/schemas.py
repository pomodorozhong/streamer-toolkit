import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone


@dataclass
class ChatMessage:
    channel: str
    username: str
    message: str
    timestamp: str

    @classmethod
    def from_twitch(cls, channel: str, username: str, message: str) -> "ChatMessage":
        return cls(
            channel=channel.lstrip("#"),
            username=username,
            message=message,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def to_json(self) -> bytes:
        return json.dumps(asdict(self)).encode("utf-8")

    @classmethod
    def from_json(cls, data: bytes) -> "ChatMessage":
        payload = json.loads(data.decode("utf-8"))
        return cls(**payload)

    def format_log_line(self) -> str:
        return f"[{self.timestamp}] #{self.channel} {self.username}: {self.message}"

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
TWITCH_CHANNEL = os.getenv("TWITCH_CHANNEL", "")
CHAT_LOG_PATH = Path(os.getenv("CHAT_LOG_PATH", "logs/chat.log"))
CHAT_WEB_HOST = os.getenv("CHAT_WEB_HOST", "127.0.0.1")
CHAT_WEB_PORT = int(os.getenv("CHAT_WEB_PORT", "8080"))
CHAT_WEB_MAX_HISTORY = int(os.getenv("CHAT_WEB_MAX_HISTORY", "500"))

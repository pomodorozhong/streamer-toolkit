from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from streamer_toolkit.sdk.config_store import get_config_store

load_dotenv()

DEFAULT_RABBITMQ_URL = "amqp://guest:guest@localhost:5672/"


def get_rabbitmq_url() -> str:
    env_value = os.getenv("RABBITMQ_URL")
    if env_value:
        return env_value
    manifest = get_config_store().load()
    return str(manifest.global_.get("rabbitmq_url", DEFAULT_RABBITMQ_URL))

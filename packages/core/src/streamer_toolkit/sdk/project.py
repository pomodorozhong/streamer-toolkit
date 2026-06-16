from __future__ import annotations

import os
from pathlib import Path

from streamer_toolkit.sdk.config_store import get_config_store


def get_project_root() -> Path:
    env_root = os.getenv("STREAMER_TOOLKIT_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return get_config_store().path.parent.resolve()


def get_pyproject_path() -> Path:
    return get_project_root() / "pyproject.toml"

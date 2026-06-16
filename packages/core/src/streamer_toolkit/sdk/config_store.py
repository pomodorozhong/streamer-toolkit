from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import BaseModel

from streamer_toolkit.sdk.config import Manifest, default_manifest_path, example_manifest_path_for

T = TypeVar("T", bound=BaseModel)


def _yaml_safe(value: object) -> object:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _yaml_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_yaml_safe(item) for item in value]
    return value


class ConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or self._resolve_path()

    @staticmethod
    def _resolve_path() -> Path:
        env_path = os.getenv("STREAMER_TOOLKIT_MANIFEST")
        if env_path:
            return Path(env_path)
        return default_manifest_path()

    @property
    def path(self) -> Path:
        return self._path

    def _ensure_manifest_file(self) -> None:
        if self._path.exists():
            return
        example = example_manifest_path_for(self._path)
        if example.exists():
            self._path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(example, self._path)

    def load(self) -> Manifest:
        self._ensure_manifest_file()
        if not self._path.exists():
            return Manifest()
        raw = yaml.safe_load(self._path.read_text()) or {}
        return Manifest.model_validate(raw)

    def save(self, manifest: Manifest) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = _yaml_safe(manifest.model_dump(by_alias=True))
        self._path.write_text(yaml.safe_dump(data, sort_keys=False, default_flow_style=False))

    def get_module_config(self, module_id: str) -> dict:
        manifest = self.load()
        entry = manifest.modules.get(module_id)
        if entry is None:
            return {}
        return dict(entry.config)

    def get_typed(self, module_id: str, model: type[T]) -> T:
        return model.model_validate(self.get_module_config(module_id))

    def update_module_config(self, module_id: str, patch: dict) -> dict:
        manifest = self.load()
        entry = manifest.modules.get(module_id)
        if entry is None:
            from streamer_toolkit.sdk.config import ModuleEntry

            entry = ModuleEntry(enabled=False, config={})
            manifest.modules[module_id] = entry
        merged = {**entry.config, **patch}
        entry.config = _yaml_safe(merged)
        self.save(manifest)
        return dict(entry.config)

    def set_enabled(self, module_id: str, enabled: bool) -> None:
        manifest = self.load()
        entry = manifest.modules.get(module_id)
        if entry is None:
            from streamer_toolkit.sdk.config import ModuleEntry

            entry = ModuleEntry(enabled=enabled, config={})
            manifest.modules[module_id] = entry
        else:
            entry.enabled = enabled
        self.save(manifest)

    def is_enabled(self, module_id: str) -> bool:
        manifest = self.load()
        entry = manifest.modules.get(module_id)
        return bool(entry and entry.enabled)

    def ensure_module(self, module_id: str, *, enabled: bool = False, config: dict | None = None) -> None:
        manifest = self.load()
        if module_id in manifest.modules:
            return
        from streamer_toolkit.sdk.config import ModuleEntry

        manifest.modules[module_id] = ModuleEntry(enabled=enabled, config=config or {})
        self.save(manifest)

    def remove_module(self, module_id: str) -> None:
        manifest = self.load()
        if module_id not in manifest.modules:
            return
        del manifest.modules[module_id]
        self.save(manifest)


_store: ConfigStore | None = None


def get_config_store() -> ConfigStore:
    global _store
    if _store is None:
        _store = ConfigStore()
    return _store


def set_config_store(store: ConfigStore) -> None:
    global _store
    _store = store

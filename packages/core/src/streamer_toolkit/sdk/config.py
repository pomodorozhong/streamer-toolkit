from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_manifest_path() -> Path:
    return Path.cwd() / "modules.yaml"


def example_manifest_path_for(manifest_path: Path) -> Path:
    return manifest_path.parent / "modules.example.yaml"


class BaseModuleConfig(BaseSettings):
    """Base class for per-module config. Subclasses define module-specific fields."""

    model_config = SettingsConfigDict(extra="ignore")


class ModuleEntry(BaseModel):
    enabled: bool = False
    config: dict = Field(default_factory=dict)


class Manifest(BaseModel):
    global_: dict = Field(default_factory=dict, alias="global")
    modules: dict[str, ModuleEntry] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import APIRouter


@dataclass(frozen=True)
class NavItem:
    label: str
    path: str
    module_id: str | None = None
    icon: str | None = None


class DashboardExtension(Protocol):
    module_id: str
    title: str
    description: str

    def nav_items(self) -> list[NavItem]: ...

    def mount_admin(self) -> APIRouter | None:
        """Routes mounted at /admin/m/{module_id}/"""
        ...

    def mount_api(self) -> APIRouter | None:
        """Routes mounted at /api/m/{module_id}/"""
        ...


def uses_custom_config_ui(ext: DashboardExtension) -> bool:
    return ext.mount_admin() is not None

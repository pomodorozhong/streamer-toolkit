from __future__ import annotations

from st_chat_web.dashboard.api import api_router
from st_chat_web.dashboard.routes import admin_router
from streamer_toolkit.sdk.dashboard import NavItem


class ChatWebDashboard:
    module_id = "sub_chat_web"
    title = "Live Chat Web"
    description = "Browser-based live chat viewer with theme and bind settings"

    def nav_items(self) -> list[NavItem]:
        return [NavItem(label="Live Chat Web", path="/admin/m/sub_chat_web/", module_id="sub_chat_web")]

    def mount_admin(self):
        return admin_router

    def mount_api(self):
        return api_router


def create_extension() -> ChatWebDashboard:
    return ChatWebDashboard()

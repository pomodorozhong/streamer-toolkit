from __future__ import annotations

from st_demo_wizard.dashboard.api import api_router
from st_demo_wizard.dashboard.routes import admin_router
from streamer_toolkit.sdk.dashboard import NavItem


class DemoWizardDashboard:
    module_id = "tool_demo_wizard"
    title = "Alert Wizard"
    description = "Example tool module with a multi-step config wizard"

    def nav_items(self) -> list[NavItem]:
        return [NavItem(label="Alert Wizard", path="/admin/m/tool_demo_wizard/", module_id="tool_demo_wizard")]

    def mount_admin(self):
        return admin_router

    def mount_api(self):
        return api_router


def create_extension() -> DemoWizardDashboard:
    return DemoWizardDashboard()

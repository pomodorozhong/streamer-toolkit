# Module authoring

How to add a module to the monorepo or publish as a standalone package.

## Monorepo module (this repo)

1. Create `packages/modules/<name>/` with:

```
packages/modules/my-module/
├── pyproject.toml
└── src/st_my_module/
    ├── config.py           # Pydantic config (required for processes)
    ├── subscriber.py         # or publisher.py
    └── dashboard/            # optional custom UI
        ├── extension.py
        ├── routes.py
        ├── api.py
        └── templates/
```

2. Register entry points in `pyproject.toml`:

```toml
[project]
name = "streamer-toolkit-my-module"
dependencies = ["streamer-toolkit-core"]

[project.entry-points."streamer_toolkit.subscribers"]
my_module = "st_my_module.subscriber"

[project.entry-points."streamer_toolkit.dashboard"]
my_module = "st_my_module.dashboard.extension:create_extension"
```

3. Add to workspace root `pyproject.toml`:

```toml
[project]
dependencies = [..., "streamer-toolkit-my-module"]

[tool.uv.workspace]
members = [..., "packages/modules/my-module"]

[tool.uv.sources]
streamer-toolkit-my-module = { workspace = true }
```

4. Add defaults to `modules.yaml` and run `uv sync`.

## Adding / removing modules (dashboard)

Open **Add / Remove** in the dashboard sidebar (`/admin/modules/manage`).

- **GitHub** — installs with `uv add git+https://github.com/owner/repo.git[@ref]`
- **PyPI** — installs with `uv add streamer-toolkit-<name>`
- **Remove** — runs `uv remove` for external packages and deletes their `modules.yaml` entries

Built-in workspace packages are listed but cannot be removed from the UI.

After install/remove, the dashboard updates automatically (module list, sidebar, and routes). A page reload is enough to see changes in the UI.

### API

```bash
# List installable module packages
curl http://127.0.0.1:9000/api/packages

# Install from GitHub
curl -X POST http://127.0.0.1:9000/api/packages/install \
  -H "Content-Type: application/json" \
  -d '{"source":"github","repo":"owner/streamer-toolkit-sub-example","ref":"main"}'

# Install from PyPI
curl -X POST http://127.0.0.1:9000/api/packages/install \
  -H "Content-Type: application/json" \
  -d '{"source":"pypi","package":"streamer-toolkit-sub-example"}'

# Remove external package
curl -X DELETE http://127.0.0.1:9000/api/packages/streamer-toolkit-sub-example
```

Set `STREAMER_TOOLKIT_ROOT` if `modules.yaml` is not at the project root.

## Standalone module repo

Same package layout, published to PyPI or installed from git:

```bash
uv add streamer-toolkit-my-module
```

Entry points are discovered automatically when the package is installed.

## Process module contract

```python
from streamer_toolkit.processes.registry import register_subscriber
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "my_module"

@register_subscriber(
    module_id=MODULE_ID,
    exchange=Exchanges.TWITCH_CHAT,
    queue="twitch.chat.my_module",
    description="...",
    config_schema=MyModuleConfig,
)
def main() -> None:
    cfg = get_config_store().get_typed(MODULE_ID, MyModuleConfig)
    ...

if __name__ == "__main__":
    main()
```

## Custom dashboard contract

```python
# dashboard/extension.py
from streamer_toolkit.sdk.dashboard import NavItem

class MyModuleDashboard:
    module_id = "my_module"
    title = "My Module"
    description = "..."

    def nav_items(self) -> list[NavItem]:
        return [NavItem(label="My Module", path="/admin/m/my_module/", module_id="my_module")]

    def mount_admin(self):
        return admin_router  # FastAPI APIRouter

    def mount_api(self):
        return api_router     # optional module-specific APIs

def create_extension() -> MyModuleDashboard:
    return MyModuleDashboard()
```

Mount conventions (enforced by core):

- Admin UI: `/admin/m/{module_id}/*`
- Module API: `/api/m/{module_id}/*`
- Shared config: `GET/PUT /api/config/{module_id}`

Persist config through `get_config_store()` — do not write `modules.yaml` directly.

## Embedded shell (required)

Module dashboards must render **inside** the core shell so the sidebar stays visible. Do not ship standalone full-page HTML.

**Routes** — use `render_module_page`:

```python
from streamer_toolkit.dashboard.render import render_module_page

@admin_router.get("/")
def settings_page(request: Request):
    return render_module_page(
        request,
        module_id="my_module",
        template_name="settings.html",
        module_template_dir=_templates_dir(),
        page_context={"module_id": "my_module", ...},
    )
```

**Templates** — extend core `base.html` and fill blocks only:

```jinja
{% extends "base.html" %}
{% block title %}My Module{% endblock %}
{% block head %}<style>/* module-specific CSS */</style>{% endblock %}
{% block content %}
  <h1>My Module</h1>
  ...
{% endblock %}
{% block scripts %}<script>...</script>{% endblock %}
```

`render_module_page` loads core + module template dirs, so `extends "base.html"` resolves from core automatically.

## Examples in this repo

| Package folder | Module ID | Type |
|----------------|-----------|------|
| `pub-twitch-chat` | `pub_twitch_chat` | publisher |
| `sub-chat-web` | `sub_chat_web` | subscriber + custom dashboard |
| `tool-demo-wizard` | `tool_demo_wizard` | tool (dashboard only) |

External example: [streamer-toolkit-sub-chat-logger](https://github.com/YOUR_USER/streamer-toolkit-sub-chat-logger) (`sub_chat_logger`) — install from GitHub via the dashboard.

### Module ID prefixes

| Prefix | Role |
|--------|------|
| `pub_` | Publisher |
| `sub_` | Subscriber |
| `tool_` | Tool module (no pub/sub process) |

## Package data (templates)

Include templates in the wheel via hatch:

```toml
[tool.hatch.build.targets.wheel.force-include]
"src/st_my_module/dashboard/templates" = "st_my_module/dashboard/templates"
```

Load templates via `render_module_page` (see above) or `module_templates()` from `streamer_toolkit.dashboard.render`.

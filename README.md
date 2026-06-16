# Streamer Toolkit

A modular Twitch chat pub/sub toolkit built as a **uv workspace monorepo**. Publishers and subscribers are installable packages; configuration and module management go through a centralized admin dashboard.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker (for RabbitMQ)

## Quickstart

### 1. Install dependencies

```bash
uv sync
```

### 2. Configure modules

On first run, the toolkit copies `modules.example.yaml` to `modules.yaml` (local, gitignored). Edit `modules.yaml` and set your Twitch channel:

```yaml
modules:
  pub_twitch_chat:
    config:
      twitch_channel: your_channel_name
```

### 3. Start RabbitMQ

```bash
docker compose up -d
```

Management UI: http://localhost:15672 (guest / guest)

### 4. Run chat pipeline

```bash
uv run streamer-toolkit run
```

This starts all **enabled** modules:

| Module ID | Role | Output |
|-----------|------|--------|
| `pub_twitch_chat` | publisher | Twitch IRC → RabbitMQ |
| `sub_chat_logger` | subscriber | RabbitMQ → `logs/chat.log` (install from GitHub) |
| `sub_chat_web` | subscriber | RabbitMQ → http://127.0.0.1:8080 |

### 5. Admin dashboard

```bash
uv run streamer-toolkit dashboard
```

Open http://127.0.0.1:9000/admin

- **Live Chat Web** — custom settings UI (`/admin/m/sub_chat_web/`)
- **Alert Wizard** — example tool module (`/admin/m/tool_demo_wizard/`)
- **Add / Remove** — install modules from GitHub or PyPI (`/admin/modules/manage`)
- `sub_chat_logger` / `pub_twitch_chat` — generic JSON settings forms

## Module ID prefixes

| Prefix | Role | Example |
|--------|------|---------|
| `pub_` | Publisher | `pub_twitch_chat` |
| `sub_` | Subscriber | `sub_chat_web` |
| `tool_` | Tool (no pub/sub process) | `tool_demo_wizard` |

## CLI

```bash
uv run streamer-toolkit list
uv run streamer-toolkit run                              # all enabled modules
uv run streamer-toolkit run pub_twitch_chat sub_chat_web  # specific modules
uv run streamer-toolkit run --publishers
uv run streamer-toolkit dashboard --port 9000
```

## Monorepo layout

```
streamer-toolkit/
├── modules.example.yaml
├── packages/
│   ├── core/
│   └── modules/
│       ├── pub-twitch-chat/
│       ├── sub-chat-web/
│       └── tool-demo-wizard/
```

`sub_chat_logger` lives in a separate repo: [streamer-toolkit-sub-chat-logger](../streamer-toolkit-sub-chat-logger) — install via dashboard or `uv add git+https://github.com/YOU/streamer-toolkit-sub-chat-logger.git`.

## Documentation

- [Architecture](docs/architecture.md)
- [CLI reference](docs/cli.md)
- [Module authoring](docs/module-authoring.md)

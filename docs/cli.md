# CLI reference

```bash
uv run streamer-toolkit <command>
```

## `list`

```bash
uv run streamer-toolkit list
```

## `run`

```bash
uv run streamer-toolkit run
uv run streamer-toolkit run pub_twitch_chat sub_chat_web
uv run streamer-toolkit run --publishers
uv run streamer-toolkit run --subscribers
```

### Module IDs

| Module ID | Kind | Description |
|-----------|------|-------------|
| `pub_twitch_chat` | publisher | Twitch IRC → RabbitMQ |
| `sub_chat_logger` | subscriber | RabbitMQ → log file |
| `sub_chat_web` | subscriber | RabbitMQ → live web UI |
| `tool_demo_wizard` | tool | Example wizard UI (no process) |

## `dashboard`

```bash
uv run streamer-toolkit dashboard
uv run streamer-toolkit dashboard --port 9000
```

| URL | Purpose |
|-----|---------|
| `/admin` | Module overview |
| `/admin/modules/manage` | Install / remove module packages (GitHub or PyPI) |
| `/admin/m/sub_chat_web/` | Custom settings UI |
| `/admin/m/tool_demo_wizard/` | Example tool wizard |
| `/api/config/{module_id}` | Shared config API |

## Configuration

```yaml
modules:
  sub_chat_web:
    enabled: false
```

```bash
curl -X POST http://127.0.0.1:9000/api/modules/sub_chat_web/enable \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'
```

## Troubleshooting

**`twitch_channel must be set`** — set `modules.pub_twitch_chat.config.twitch_channel` in `modules.yaml`.

**RabbitMQ connection refused** — run `docker compose up -d`.

**Port in use** — change `modules.sub_chat_web.config.port`.

**Config not applied** — restart the affected process.

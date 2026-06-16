# Architecture

Streamer Toolkit is a **uv workspace monorepo** with a small core and installable modules.

## Layout

```
streamer-toolkit/
├── pyproject.toml
├── modules.example.yaml   # committed template
├── modules.yaml           # local copy (gitignored, auto-created on first load)
├── packages/
│   ├── core/
│   │   └── src/streamer_toolkit/
│   └── modules/
│       ├── pub-twitch-chat/
│       ├── sub-chat-logger/
│       ├── sub-chat-web/
```

## Module ID prefixes

| Prefix | Role | Entry point group | Example |
|--------|------|-------------------|---------|
| `pub_` | Publisher | `streamer_toolkit.publishers` | `pub_twitch_chat` |
| `sub_` | Subscriber | `streamer_toolkit.subscribers` | `sub_chat_web` |

Notice: the `tool_` refers to modules that are not interacting with RabbitMQ directly.

A module's `module_id` is its stable key in `modules.yaml`, CLI, and dashboard URLs. Package folder names mirror the prefix (`pub-twitch-chat`, etc.).

## Data flow

```mermaid
flowchart LR
    Twitch[Twitch IRC] --> pub_twitch_chat
    pub_twitch_chat --> Exchange["fanout: twitch.chat"]
    Exchange --> sub_chat_logger
    Exchange --> sub_chat_web
    sub_chat_logger --> LogFile[logs/chat.log]
    sub_chat_web --> WebUI[http://host:port]
```

## Configuration

```yaml
global:
  rabbitmq_url: amqp://guest:guest@localhost:5672/

modules:
  pub_twitch_chat:
    enabled: true
    config:
      twitch_channel: mychannel
```

## Admin dashboard

- Custom UI modules: `/admin/m/{module_id}/` (embedded in core shell)
- Generic settings: `/admin/modules/{module_id}/settings`
- Shared config API: `/api/config/{module_id}`

## Process framework

```python
@register_subscriber(
    module_id="sub_chat_logger",
    exchange=Exchanges.TWITCH_CHAT,
    queue=Queues.TWITCH_CHAT_LOG,
    description="...",
    config_schema=ChatLoggerConfig,
)
def main() -> None: ...
```

See [module-authoring.md](module-authoring.md) for the full module template.

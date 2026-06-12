# Structure Design

This document describes the architecture of the Twitch chat logger and the extensible pub/sub process framework it is built on.

## Project layout

```
streamer-toolkit/
├── docker-compose.yml          # RabbitMQ for local development
├── .env.example                # Environment variable template
├── pyproject.toml
├── uv.lock
├── README.md                   # Quickstart guide
├── doc/
│   ├── architecture.md         # This file
│   └── cli.md                  # CLI reference
├── logs/                       # Runtime chat logs (gitignored)
└── app/
    ├── main.py                 # CLI entry point
    ├── config.py               # Shared environment config
    ├── processes/
    │   ├── registry.py         # Process registry and decorators
    │   ├── base.py             # ProcessSpec dataclasses
    │   └── runner.py           # Subprocess orchestration
    ├── messaging/
    │   ├── topology.py         # Exchange and queue names
    │   ├── schemas.py          # ChatMessage JSON schema
    │   └── rabbitmq.py         # Shared RabbitMQ helpers
    ├── publishers/
    │   ├── twitch_irc.py       # Anonymous read-only Twitch IRC client
    │   └── twitch_chat.py      # pub1: Twitch IRC → RabbitMQ
    └── subscribers/
        └── chat_file_logger.py # sub1: RabbitMQ → file
```

| Package | Responsibility |
|---------|----------------|
| `app/main.py` | CLI that lists and runs registered processes |
| `app/processes/` | Registry, specs, and subprocess runner |
| `app/messaging/` | RabbitMQ topology, message schema, shared helpers |
| `app/publishers/` | Publisher process modules (one per source) |
| `app/subscribers/` | Subscriber process modules (one per sink) |

## Process framework

The project is a small process framework. Publishers and subscribers register themselves at import time; the orchestrator discovers them automatically.

```mermaid
flowchart TB
    subgraph framework [Process framework]
        Registry[ProcessRegistry]
        Runner[SubprocessRunner]
        CLI[app.main CLI]
        CLI --> Registry
        CLI --> Runner
        Runner --> Registry
    end

    subgraph publishers [app/publishers/]
        Pub1[twitch_chat.py - pub1]
        PubN["future publishers..."]
    end

    subgraph subscribers [app/subscribers/]
        Sub1[chat_file_logger.py - sub1]
        SubN["future subscribers..."]
    end

    Pub1 -->|register| Registry
    Sub1 -->|register| Registry
    Runner -->|spawn| Pub1
    Runner -->|spawn| Sub1
```

### ProcessSpec model

Every process is described by a frozen dataclass:

- **ProcessSpec** — `name`, `module`, `description`, `kind` (`publisher` or `subscriber`)
- **PublisherSpec** — adds `exchange`
- **SubscriberSpec** — adds `exchange` and `queue`

Decorators attach specs when a module is imported:

```python
@register_publisher(name="pub1", exchange=Exchanges.TWITCH_CHAT, description="...")
def main(): ...

@register_subscriber(name="sub1", exchange=..., queue=..., description="...")
def main(): ...
```

### Auto-discovery

`app/publishers/__init__.py` and `app/subscribers/__init__.py` use `pkgutil.iter_modules` to import every module in their package. Importing a module runs its decorator and registers the process. No manual list is maintained.

### Runner

`app/processes/runner.py` spawns each process as `python -m <module>`, prefixes stdout with `[process_name]`, and handles graceful shutdown on `SIGINT` / `SIGTERM`.

## Messaging topology

RabbitMQ uses a **fanout exchange** for pub/sub. One publisher fans out to multiple subscriber queues without knowing about them.

```mermaid
flowchart LR
    subgraph twitch [Twitch]
        IRC[Twitch IRC]
    end

    subgraph pub1_proc [pub1]
        TwitchClient[Twitch IRC client]
        Publisher[RabbitMQ publisher]
        TwitchClient --> Publisher
    end

    subgraph rabbit [RabbitMQ]
        Exchange["fanout: twitch.chat"]
        Queue["queue: twitch.chat.log"]
        Exchange --> Queue
    end

    subgraph sub1_proc [sub1]
        Subscriber[RabbitMQ subscriber]
        FileLog["logs/chat.log"]
        Subscriber --> FileLog
    end

    IRC --> TwitchClient
    Publisher --> Exchange
    Queue --> Subscriber
```

### Exchange and queue names

Defined in `app/messaging/topology.py`:

| Constant | Value | Used by |
|----------|-------|---------|
| `Exchanges.TWITCH_CHAT` | `twitch.chat` | pub1 (publish), sub1 (bind) |
| `Queues.TWITCH_CHAT_LOG` | `twitch.chat.log` | sub1 (consume) |

### Message schema

`ChatMessage` in `app/messaging/schemas.py`:

```json
{
  "channel": "channelname",
  "username": "viewer",
  "message": "hello",
  "timestamp": "2026-06-12T10:00:00+00:00"
}
```

Publishers serialize with `ChatMessage.to_json()`. Subscribers deserialize with `ChatMessage.from_json()`.

## Configuration model

| Variable | Scope | Purpose |
|----------|-------|---------|
| `RABBITMQ_URL` | Shared | AMQP connection URL |
| `TWITCH_CHANNEL` | pub1 | Channel to read chat from (no token required) |
| `CHAT_LOG_PATH` | sub1 | Output log file path |

Shared config lives in `app/config.py`. Per-process env vars are read in each process module.

## Twitch chat ingestion (pub1)

pub1 reads chat via **anonymous IRC** — no OAuth token required.

- Connects to `wss://irc-ws.chat.twitch.tv:443`
- Uses a random `justinfan#####` nickname (Twitch's read-only anonymous account pattern)
- Joins the channel from `TWITCH_CHANNEL` and listens for `PRIVMSG` events
- Automatically reconnects on disconnect

This is read-only: you can receive chat messages but cannot send messages or run authenticated Twitch API calls.

## Adding a new process

### New subscriber (e.g. sub2)

1. Add a queue name to `app/messaging/topology.py`:

   ```python
   class Queues:
       TWITCH_CHAT_LOG = "twitch.chat.log"
       TWITCH_CHAT_ALERTS = "twitch.chat.alerts"
   ```

2. Create `app/subscribers/chat_alerts.py`:

   ```python
   from app.messaging.topology import Exchanges, Queues
   from app.processes.registry import register_subscriber

   @register_subscriber(
       name="sub2",
       exchange=Exchanges.TWITCH_CHAT,
       queue=Queues.TWITCH_CHAT_ALERTS,
       description="Alert on chat keywords",
   )
   def main():
       ...
   ```

3. Run: `uv run python -m app.main run pub1 sub2`

No changes to `main.py`, `runner.py`, or existing processes.

### New publisher (e.g. pub2)

1. Add an exchange to `topology.py` if needed (or reuse an existing one).
2. Create `app/publishers/youtube_chat.py` with `@register_publisher` and `main()`.
3. Run: `uv run python -m app.main run pub2 sub1`

The module is auto-discovered on the next `list` or `run` command.

# Streamer Toolkit

A Python pub/sub chat logger that streams Twitch IRC messages through RabbitMQ. Built with an extensible process framework so new publishers and subscribers can be added without changing the orchestrator.

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker (for RabbitMQ)

## Quickstart

### 1. Install dependencies

```bash
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set:

| Variable | Description |
|----------|-------------|
| `TWITCH_CHANNEL` | Channel to read chat from (no `#`) |

No Twitch OAuth token is required. pub1 connects anonymously via IRC using a read-only `justinfan` nickname.

### 3. Start RabbitMQ

```bash
docker compose up -d
```

Management UI: http://localhost:15672 (guest / guest)

### 4. Run

```bash
uv run python -m app.main run
```

This starts `pub1` (Twitch → RabbitMQ), `sub1` (RabbitMQ → `logs/chat.log`), and `sub2` (RabbitMQ → live web UI at http://127.0.0.1:8080).

List available processes:

```bash
uv run python -m app.main list
```

## Documentation

- [Structure design](doc/architecture.md) — project layout, process framework, messaging topology, extensibility
- [CLI usage](doc/cli.md) — commands, flags, workflows, troubleshooting

## Project structure

```
app/
├── main.py              # CLI orchestrator
├── processes/           # Registry, runner, process specs
├── messaging/           # RabbitMQ topology, schemas, helpers
├── publishers/          # pub1: twitch_chat.py
└── subscribers/       # sub1: chat_file_logger.py
```

See [doc/architecture.md](doc/architecture.md) for full details.

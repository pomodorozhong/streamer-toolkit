# CLI Usage

Install dependencies first: `uv sync`

Entry point:

```bash
uv run python -m app.main <command>
```

## Commands

### `list`

List all registered publishers and subscribers.

```bash
uv run python -m app.main list
```

Example output:

```
Publishers:
  pub1     Twitch IRC chat → RabbitMQ

Subscribers:
  sub1     RabbitMQ chat messages → logs/chat.log
  sub2     RabbitMQ chat messages → live web UI
```

### `run`

Start one or more registered processes as subprocesses.

```bash
# Start all registered processes
uv run python -m app.main run

# Start specific processes by name
uv run python -m app.main run pub1 sub1

# Start a single process
uv run python -m app.main run pub1

# Start all publishers
uv run python -m app.main run --publishers

# Start all subscribers
uv run python -m app.main run --subscribers
```

Process stdout is prefixed with the process name, e.g. `[pub1] Connected to Twitch`.

## Standalone execution

Each process can run without the orchestrator:

```bash
uv run python -m app.publishers.twitch_chat
uv run python -m app.subscribers.chat_file_logger
uv run python -m app.subscribers.chat_web
```

Use this for debugging a single process in isolation.

## Common workflows

### Full stack (publisher + subscriber)

```bash
docker compose up -d
uv run python -m app.main run pub1 sub1
```

Chat messages are written to `logs/chat.log` (or the path set in `CHAT_LOG_PATH`). Open http://127.0.0.1:8080 for the live web viewer (`sub2`).

### Publisher only (inspect RabbitMQ)

```bash
uv run python -m app.main run pub1
```

Use the RabbitMQ management UI at http://localhost:15672 (guest/guest) to verify messages on the `twitch.chat` exchange.

### Subscriber only (replay from existing queue)

```bash
uv run python -m app.main run sub1
```

Requires RabbitMQ to be running and messages already in the queue.

### Adding a second subscriber

After creating and registering `sub2`:

```bash
uv run python -m app.main run pub1 sub1 sub2
```

## Exit codes and signals

| Event | Behavior |
|-------|----------|
| `Ctrl+C` (SIGINT) | Sends SIGTERM to all child processes, waits up to 10s, then kills |
| Child exits with code 0 | Removed from the process group; others keep running |
| Child exits with non-zero code | Remaining children are stopped; runner exits with non-zero code |
| Unknown process name | Prints error, exits with code 1 |
| No processes to run | Prints error, exits with code 1 |

## Troubleshooting

### `Unknown process: <name>`

The process name is not registered. Run `uv run python -m app.main list` to see available names. Ensure the module exists under `app/publishers/` or `app/subscribers/` and uses the `@register_publisher` or `@register_subscriber` decorator.

### RabbitMQ connection refused

Start RabbitMQ:

```bash
docker compose up -d
```

Verify `RABBITMQ_URL` in `.env` matches your broker (default: `amqp://guest:guest@localhost:5672/`).

### `TWITCH_CHANNEL must be set`

Copy `.env.example` to `.env` and set `TWITCH_CHANNEL` to the channel you want to read. No OAuth token is required.

### No messages in log file

1. Confirm pub1 is running and connected to Twitch.
2. Confirm sub1 is running and bound to `twitch.chat.log`.
3. Check that the Twitch channel has active chat.
4. Verify `CHAT_LOG_PATH` points to the file you are checking.

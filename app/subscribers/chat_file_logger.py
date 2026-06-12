import sys

from app.config import CHAT_LOG_PATH
from app.messaging.rabbitmq import connect_blocking, consume_json, setup_subscriber_channel
from app.messaging.schemas import ChatMessage
from app.messaging.topology import Exchanges, Queues
from app.processes.registry import register_subscriber


@register_subscriber(
    name="sub1",
    exchange=Exchanges.TWITCH_CHAT,
    queue=Queues.TWITCH_CHAT_LOG,
    description="RabbitMQ chat messages → logs/chat.log",
)
def main() -> None:
    CHAT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = connect_blocking()
    channel = connection.channel()
    setup_subscriber_channel(channel, Exchanges.TWITCH_CHAT, Queues.TWITCH_CHAT_LOG)

    def handle_message(body: bytes) -> None:
        chat_message = ChatMessage.from_json(body)
        with CHAT_LOG_PATH.open("a", encoding="utf-8") as log_file:
            log_file.write(chat_message.format_log_line() + "\n")

    print(f"Writing chat log to {CHAT_LOG_PATH}", file=sys.stderr)
    try:
        consume_json(channel, Queues.TWITCH_CHAT_LOG, handle_message)
    except KeyboardInterrupt:
        print("Shutting down sub1...", file=sys.stderr)
    finally:
        if connection.is_open:
            connection.close()


if __name__ == "__main__":
    main()

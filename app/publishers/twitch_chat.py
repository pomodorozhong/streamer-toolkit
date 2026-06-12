import asyncio
import sys

from app.config import TWITCH_CHANNEL
from app.messaging.rabbitmq import connect_async, declare_fanout_exchange, publish_json
from app.messaging.schemas import ChatMessage
from app.messaging.topology import Exchanges
from app.processes.registry import register_publisher
from app.publishers.twitch_irc import listen_anonymous_with_reconnect


@register_publisher(
    name="pub1",
    exchange=Exchanges.TWITCH_CHAT,
    description="Twitch IRC chat → RabbitMQ",
)
def main() -> None:
    if not TWITCH_CHANNEL:
        print("TWITCH_CHANNEL must be set.", file=sys.stderr)
        raise SystemExit(1)

    asyncio.run(run())


async def run() -> None:
    connection = await connect_async()
    channel = await connection.channel()
    exchange = await declare_fanout_exchange(channel, Exchanges.TWITCH_CHAT)

    async def on_message(channel_name: str, username: str, message: str) -> None:
        chat_message = ChatMessage.from_twitch(
            channel=channel_name,
            username=username,
            message=message,
        )
        await publish_json(exchange, chat_message.to_json())

    print(
        f"Listening to #{TWITCH_CHANNEL.lstrip('#')} via anonymous IRC (no token required)",
        file=sys.stderr,
    )
    await listen_anonymous_with_reconnect(TWITCH_CHANNEL, on_message)


if __name__ == "__main__":
    main()

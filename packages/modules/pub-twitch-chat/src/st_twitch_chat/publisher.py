import asyncio
import sys

from st_twitch_chat.config import TwitchChatConfig
from st_twitch_chat.irc import listen_anonymous_with_reconnect
from streamer_toolkit.messaging.rabbitmq import connect_async, declare_fanout_exchange, publish_json
from streamer_toolkit.messaging.schemas import ChatMessage
from streamer_toolkit.messaging.topology import Exchanges
from streamer_toolkit.processes.registry import register_publisher
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "pub_twitch_chat"


@register_publisher(
    module_id=MODULE_ID,
    exchange=Exchanges.TWITCH_CHAT,
    description="Twitch IRC chat → RabbitMQ",
    config_schema=TwitchChatConfig,
)
def main() -> None:
    cfg = get_config_store().get_typed(MODULE_ID, TwitchChatConfig)
    if not cfg.twitch_channel:
        print("twitch_channel must be set in modules.yaml.", file=sys.stderr)
        raise SystemExit(1)

    asyncio.run(run(cfg))


async def run(cfg: TwitchChatConfig) -> None:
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

    channel_name = cfg.twitch_channel.lstrip("#")
    print(
        f"Listening to #{channel_name} via anonymous IRC (no token required)",
        file=sys.stderr,
    )
    await listen_anonymous_with_reconnect(cfg.twitch_channel, on_message)


if __name__ == "__main__":
    main()

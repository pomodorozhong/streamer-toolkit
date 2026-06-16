from collections.abc import Callable

import aio_pika
import pika
from aio_pika import DeliveryMode, ExchangeType, Message

from streamer_toolkit.sdk.settings import get_rabbitmq_url


async def connect_async() -> aio_pika.RobustConnection:
    return await aio_pika.connect_robust(get_rabbitmq_url())


async def declare_fanout_exchange(channel: aio_pika.Channel, exchange_name: str) -> aio_pika.Exchange:
    return await channel.declare_exchange(exchange_name, ExchangeType.FANOUT, durable=True)


async def publish_json(exchange: aio_pika.Exchange, payload: bytes) -> None:
    await exchange.publish(
        Message(body=payload, delivery_mode=DeliveryMode.PERSISTENT),
        routing_key="",
    )


def connect_blocking() -> pika.BlockingConnection:
    parameters = pika.URLParameters(get_rabbitmq_url())
    return pika.BlockingConnection(parameters)


def setup_subscriber_channel(
    channel: pika.adapters.blocking_connection.BlockingChannel,
    exchange_name: str,
    queue_name: str,
) -> pika.adapters.blocking_connection.BlockingChannel:
    channel.exchange_declare(exchange=exchange_name, exchange_type="fanout", durable=True)
    channel.queue_declare(queue=queue_name, durable=True)
    channel.queue_bind(queue=queue_name, exchange=exchange_name)
    channel.basic_qos(prefetch_count=1)
    return channel


def consume_json(
    channel: pika.adapters.blocking_connection.BlockingChannel,
    queue_name: str,
    handler: Callable[[bytes], None],
) -> None:
    def on_message(
        ch: pika.adapters.blocking_connection.BlockingChannel,
        method: pika.spec.Basic.Deliver,
        properties: pika.spec.BasicProperties,
        body: bytes,
    ) -> None:
        try:
            handler(body)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            raise

    channel.basic_consume(queue=queue_name, on_message_callback=on_message, auto_ack=False)
    channel.start_consuming()

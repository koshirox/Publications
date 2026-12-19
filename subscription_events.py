import asyncio
import json
import os

import aio_pika
from aio_pika.exceptions import AMQPException

QUEUE = "publications.subscriptions"


def rabbitmq_url() -> str:
    return os.getenv("RABBITMQ_URL", "amqp://guest:guest@127.0.0.1:5672/")


async def publish_subscription(follower_id: int, author_id: int):
    event = {"follower_id": follower_id, "author_id": author_id}
    try:
        async with asyncio.timeout(2):
            async with await aio_pika.connect(rabbitmq_url()) as connection:
                channel = await connection.channel()
                await channel.declare_queue(QUEUE, durable=True)
                await channel.default_exchange.publish(
                    aio_pika.Message(body=json.dumps(event).encode()),
                    routing_key=QUEUE,
                )
    except (AMQPException, OSError, TimeoutError, ValueError):
        print("[API] Подписка сохранена, но событие не отправлено в RabbitMQ", flush=True)
        return
    print(f"[API] Отправлено событие о подписке: {event}", flush=True)

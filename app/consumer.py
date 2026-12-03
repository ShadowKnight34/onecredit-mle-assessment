"""Run: uv run python -m app.consumer"""
import asyncio
import logging
import os

import aio_pika
from app.core import InvalidEvent, parse_event
from app.db import apply_event, connect, initialize
from app.embedding import embed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


async def main():
    initialize()
    rabbit_url = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
    connection = await aio_pika.connect_robust(rabbit_url)
    async with connection:
        channel = await connection.channel(publisher_confirms=False)
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue("company-events", durable=True)
        log.info("Consuming %s", queue.name)
        async with queue.iterator() as messages:
            async for message in messages:
                try:
                    event = parse_event(message.body)
                except InvalidEvent as exc:
                    # Don't loop forever on poison messages. Leave log for audit;
                    # the owned queue has no DLQ configuration in the scaffold.
                    log.warning("Dropping malformed event id=%s: %s", message.message_id, exc)
                    await message.reject(requeue=False)
                    continue
                try:
                    with connect() as conn:
                        result = apply_event(conn, event, embed)
                    await message.ack()
                    log.info("%s %s", event["registrationNumber"], result)
                except Exception:
                    log.exception("Processing failed, requeueing event id=%s", message.message_id)
                    await message.nack(requeue=True)
                    # Avoid rapid failure loops when DB/model is unavailable.
                    await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())

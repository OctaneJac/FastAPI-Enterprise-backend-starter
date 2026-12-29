"""Consumes events from Kafka. Run with: python -m app.workers.ingestion_worker"""

import asyncio
import logging
import signal
from contextlib import asynccontextmanager, suppress

from aiokafka import AIOKafkaConsumer

from app.core.kafka import kafka_producer
from app.core.settings import get_settings
from app.modules.ingestion.application.event_router import EventRouter
from app.modules.ingestion.application.process_event import ProcessEvent
from app.modules.ingestion.domain.event import EventType
from app.modules.ingestion.infrastructure.kafka_consumer import KafkaEventConsumer
from app.modules.orders.application.order_placed_handler import OrderPlacedHandler

async def main() -> None:
    settings = get_settings()

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):  # docker stop sends SIGTERM
        loop.add_signal_handler(sig, stop.set)

    consumer = AIOKafkaConsumer(
        settings.KAFKA_EVENTS_TOPIC,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        group_id=settings.KAFKA_CONSUMER_GROUP,
        enable_auto_commit=False,  # we commit after the work is done
        auto_offset_reset="earliest",  # a new group starts from the oldest message
    )
    process_event = ProcessEvent(
        EventRouter({EventType.ORDER_PLACED: OrderPlacedHandler()})
    )

    async with asynccontextmanager(kafka_producer)() as dlq_producer:
        await consumer.start()
        try:
            adapter = KafkaEventConsumer(
                consumer, dlq_producer, settings.KAFKA_DLQ_TOPIC, process_event
            )
            consuming = asyncio.create_task(adapter.run())
            stopping = asyncio.create_task(stop.wait())
            await asyncio.wait({consuming, stopping}, return_when=asyncio.FIRST_COMPLETED)

            stopping.cancel()
            consuming.cancel()
            # Re-raises if the consumer crashed, so Docker restarts the worker.
            with suppress(asyncio.CancelledError):
                await consuming
        finally:
            await consumer.stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())

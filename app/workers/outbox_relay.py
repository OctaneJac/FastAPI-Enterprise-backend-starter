"""Publishes outbox rows to Kafka. Run ONE copy: python -m app.workers.outbox_relay

Several at once could publish a user's events out of order.
"""

import asyncio
import logging
import signal
from contextlib import asynccontextmanager, suppress

from app.core.kafka import kafka_producer
from app.core.settings import get_settings
from app.modules.ingestion.infrastructure.kafka_publisher import KafkaEventPublisher
from app.modules.ingestion.infrastructure.outbox import publish_pending

logger = logging.getLogger(__name__)


async def main() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    async with asynccontextmanager(kafka_producer)() as producer:
        publisher = KafkaEventPublisher(producer, get_settings().KAFKA_EVENTS_TOPIC)
        while not stop.is_set():
            try:
                sent = await publish_pending(publisher)
            except Exception:
                logger.exception("Outbox relay failed, will retry")
                sent = 0
            if not sent:  # nothing waiting: pause for a second
                with suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=1)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())

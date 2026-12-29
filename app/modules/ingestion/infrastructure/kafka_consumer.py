"""Reads events and hands them to the use case.

The offset is committed only after an event is handled or parked in the dead
letter topic. A crash in between means it is delivered again (at least once).
"""

import asyncio
import logging

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, ConsumerRecord, TopicPartition

from app.modules.ingestion.application.process_event import ProcessEvent
from app.modules.ingestion.infrastructure.serialization import decode

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3

class KafkaEventConsumer:
    def __init__(
        self,
        consumer: AIOKafkaConsumer,
        dlq_producer: AIOKafkaProducer,
        dlq_topic: str,
        process_event: ProcessEvent,
    ) -> None:
        self._consumer = consumer
        self._dlq_producer = dlq_producer
        self._dlq_topic = dlq_topic
        self._process_event = process_event

    async def run(self) -> None:
        async for message in self._consumer:
            await self._process(message)
            partition = TopicPartition(message.topic, message.partition)
            # The committed offset is the NEXT one to read.
            await self._consumer.commit({partition: message.offset + 1})

    async def _process(self, message: ConsumerRecord) -> None:
        try:
            event = decode(message.value)
        except (ValueError, KeyError, TypeError) as error:
            # Retrying cannot fix a broken message.
            await self._dead_letter(message, error)
            return

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                await self._process_event.execute(event)
                return
            except Exception as error:
                logger.exception("Event %s failed, attempt %d", event.id, attempt)
                if isinstance(error, OSError) or getattr(error, "connection_invalidated", False):
                    raise  # our outage, not a bad event: restart and get it again
                if attempt == MAX_ATTEMPTS:
                    await self._dead_letter(message, error)
                    return
                await asyncio.sleep(2 ** (attempt - 1))  # 1s, then 2s

    async def _dead_letter(self, message: ConsumerRecord, error: Exception) -> None:
        """If this fails the worker stops without committing, so nothing is lost."""
        logger.error(
            "Dead-lettering partition %d offset %d", message.partition, message.offset
        )
        await self._dlq_producer.send_and_wait(
            self._dlq_topic,
            value=message.value,
            key=message.key,
            headers=[("error", repr(error).encode())],
        )
import logging

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from app.modules.ingestion.domain.event import Event
from app.modules.ingestion.domain.exceptions import EventNotPublishedError
from app.modules.ingestion.infrastructure.serialization import encode

logger = logging.getLogger(__name__)

class KafkaEventPublisher:
    def __init__(self, producer: AIOKafkaProducer, topic: str) -> None:
        self._producer = producer
        self._topic = topic

    async def publish(self, event: Event) -> None:
        try:
            await self._producer.send_and_wait(
                self._topic, 
                value = encode(event),
                key = event.key.encode()
            )
            
        except KafkaError as error:
            logger.exception("Publishing event %s failed", event.id)
            raise EventNotPublishedError() from error 
"""The Kafka producer: one per process, opened at startup and closed at shutdown."""

from collections.abc import AsyncIterator
from aiokafka import AIOKafkaProducer
from app.core.settings import get_settings

async def kafka_producer() -> AsyncIterator[AIOKafkaProducer]:
    settings = get_settings()
    producer = AIOKafkaProducer(
        bootstrap_servers = settings.KAFKA_BOOTSTRAP_SERVERS,
        client_id = settings.APP_NAME,
        acks="all", # wait until every insync replica has the message
        enable_idempotence = True, #a producer retry cannot write it twice
        compression_type = "gzip",
        request_timeout_ms = 10_000,
    )
    await producer.start()
    try:
        yield producer
    finally: 
        await producer.stop() # flushes what is still buffered

        
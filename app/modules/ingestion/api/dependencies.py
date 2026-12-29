"""Gives any module's routes a ready IngestEvent."""

from typing import Annotated

from aiokafka import AIOKafkaProducer
from fastapi import Depends

from app.core.kafka import kafka_producer
from app.core.settings import get_settings
from app.modules.ingestion.application.ingest_event import IngestEvent
from app.modules.ingestion.infrastructure.kafka_publisher import KafkaEventPublisher

# "lifespan" scope: created once at startup, shared by every request.
ProducerDep = Annotated[AIOKafkaProducer, Depends(kafka_producer, scope="lifespan")]


def get_ingest_event(producer: ProducerDep) -> IngestEvent:
    publisher = KafkaEventPublisher(producer, get_settings().KAFKA_EVENTS_TOPIC)
    return IngestEvent(publisher)


IngestEventDep = Annotated[IngestEvent, Depends(get_ingest_event)]

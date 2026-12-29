"""An event: something that happened. No FastAPI or Kafka imports here"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

class EventType(StrEnum):
    ORDER_PLACED = "order.placed"

@dataclass(frozen=True, slots=True)
class Event:
    type: EventType
    payload: dict[str, Any]
    user_id: str
    key: str  # events with the same key are processed in order
    id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


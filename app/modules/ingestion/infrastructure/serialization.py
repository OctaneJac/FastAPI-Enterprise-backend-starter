"""The wire format, shared by the publisher and the consumer."""

import json
from dataclasses import asdict
from datetime import datetime

from app.modules.ingestion.domain.event import Event, EventType


def encode(event: Event) -> bytes:
    body = asdict(event) | {"occurred_at": event.occurred_at.isoformat()}
    return json.dumps(body).encode()


def decode(raw: bytes) -> Event:
    """Raises ValueError, KeyError or TypeError for a message we cannot read."""
    body = json.loads(raw)
    body["type"] = EventType(body["type"])
    body["occurred_at"] = datetime.fromisoformat(body["occurred_at"])
    return Event(**body)
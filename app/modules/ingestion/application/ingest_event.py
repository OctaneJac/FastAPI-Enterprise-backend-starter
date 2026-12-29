from typing import Any

from app.modules.ingestion.domain.event import Event, EventType
from app.modules.ingestion.domain.ports import EventPublisher


class IngestEvent:
    def __init__(self, publisher: EventPublisher) -> None:
        self._publisher = publisher

    async def execute(
        self, type: EventType, payload: dict[str, Any], user_id: str, key: str | None = None
    ) -> Event:
        # Keys are scoped to the user, so two users cannot share one.
        event = Event(
            type=type,
            payload=payload,
            user_id=user_id,
            key=f"{user_id}:{key}" if key else user_id,
        )
        await self._publisher.publish(event)
        return event
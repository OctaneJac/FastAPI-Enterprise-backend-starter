from app.modules.ingestion.domain.event import Event, EventType
from app.modules.ingestion.domain.ports import EventHandler


class EventRouter:
    """Send each event to the handler for its type."""

    def __init__(self, handlers: dict[EventType, EventHandler]) -> None:
        self._handlers = handlers

    async def handle(self, event: Event) -> None:
        # A type with no handler raises, and ends up in the dead letter topic.
        await self._handlers[event.type].handle(event)

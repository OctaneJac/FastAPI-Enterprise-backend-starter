"""What the core needs from the outside world"""

from app.modules.ingestion.domain.event import Event
from typing import Protocol

class EventPublisher(Protocol):
    async def publish(self, event: Event ) -> None:
        """Return only once the event is successfully stored"""

class EventHandler(Protocol):
    async def handle(self, event: Event) -> None:
        """Do the work for one event. It may be given the same event twice."""


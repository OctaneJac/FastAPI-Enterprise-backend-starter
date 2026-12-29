from app.modules.ingestion.domain.event import Event
from app.modules.ingestion.domain.ports import EventHandler


class ProcessEvent:
    def __init__(self, handler: EventHandler) -> None:
        self._handler = handler

    async def execute(self, event: Event) -> None:
        await self._handler.handle(event)
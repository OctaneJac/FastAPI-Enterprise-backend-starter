"""Duplicate detection for handlers."""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ingestion.infrastructure.tables import InboxEvent


async def claim(session: AsyncSession, consumer: str, event_id: str) -> bool:
    """False if already processed. Call it in the same transaction as the work."""
    statement = (
        insert(InboxEvent)
        .values(consumer=consumer, event_id=event_id)
        .on_conflict_do_nothing()
        .returning(InboxEvent.event_id)
    )
    return (await session.execute(statement)).scalar_one_or_none() is not None

"""Write events to the outbox, and publish the ones waiting there."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session
from app.modules.ingestion.domain.event import Event, EventType
from app.modules.ingestion.domain.ports import EventPublisher
from app.modules.ingestion.infrastructure.tables import OutboxEvent


def add_to_outbox(session: AsyncSession, event: Event) -> None:
    """Does not commit: the caller commits it together with its own rows."""
    session.add(
        OutboxEvent(
            event_id=event.id,
            type=event.type,
            key=event.key,
            user_id=event.user_id,
            payload=event.payload,
            occurred_at=event.occurred_at,
        )
    )


async def publish_pending(publisher: EventPublisher, limit: int = 100) -> int:
    """Publish a batch. A failure rolls back, so some events may be sent again."""
    async with async_session() as session, session.begin():
        rows = (
            await session.scalars(
                select(OutboxEvent)
                .where(OutboxEvent.published_at.is_(None))
                .order_by(OutboxEvent.seq)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for row in rows:
            await publisher.publish(
                Event(
                    id=row.event_id,
                    type=EventType(row.type),
                    key=row.key,
                    user_id=row.user_id,
                    payload=row.payload,
                    occurred_at=row.occurred_at,
                )
            )
            row.published_at = func.now()
        return len(rows)

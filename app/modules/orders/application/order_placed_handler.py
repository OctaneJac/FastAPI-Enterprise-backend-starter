from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert

from app.core.database import async_session
from app.modules.ingestion.domain.event import Event
from app.modules.orders.infrastructure.tables import Order


class OrderPlacedHandler:
    async def handle(self, event: Event) -> None:
        # The id is the event's id, so a redelivered event inserts nothing.
        statement = (
            insert(Order)
            .values(
                id=event.id,
                name=event.payload["name"],
                amount=Decimal(event.payload["amount"]),
            )
            .on_conflict_do_nothing(index_elements=[Order.id])
        )
        async with async_session() as session, session.begin():
            await session.execute(statement)

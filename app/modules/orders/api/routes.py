from typing import Annotated

from fastapi import APIRouter, status

from app.core.principal import UserPrincipal
from app.modules.authorization.dependencies import RequireAnyRole
from app.modules.authorization.domain.permissions import Role
from app.modules.ingestion.api.dependencies import IngestEventDep
from app.modules.ingestion.domain.event import EventType
from app.modules.orders.api.schemas import CreateOrderRequest
from app.shared.responses import ResponseService

router = APIRouter(prefix="/orders", tags=["orders"])

# Checks the access token first, then the role.
OrderWriter = Annotated[UserPrincipal, RequireAnyRole(Role.ADMIN, Role.MEMBER)]


@router.post("")
async def create_order(body: CreateOrderRequest, user: OrderWriter, ingest_event: IngestEventDep):
    event = await ingest_event.execute(
        type=EventType.ORDER_PLACED,
        # A string keeps the amount exact; JSON numbers become floats.
        payload={"name": body.name, "amount": str(body.amount)},
        user_id=user.id,
    )
    # 202: the event is in Kafka, the worker writes the row.
    return ResponseService.success(
        data={"order_id": event.id},
        message="Order accepted",
        status_code=status.HTTP_202_ACCEPTED,
    )

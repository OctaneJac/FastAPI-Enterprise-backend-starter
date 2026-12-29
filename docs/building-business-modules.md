# Building business modules

This document explains the pieces you can use to build a feature, using the orders module as the example. For how Kafka works underneath, see kafka-and-events.md.

## What a module looks like

    app/modules/orders/
        module.py                             register(app), called from main.py
        api/routes.py                         HTTP: who may call, what comes in, what goes out
        api/schemas.py                        request bodies
        application/order_placed_handler.py   the work done for an event
        infrastructure/tables.py              database models

Keep the business rules in application. A route should check the caller, take the input, call your code and answer.

## Dependency injection

A route says what it needs in its arguments, and FastAPI builds it for each request.

    @router.post("")
    async def create_order(body: CreateOrderRequest, user: OrderWriter, ingest_event: IngestEventDep):

The route does not know how the token is checked or how Kafka is connected. It just receives a user and something that can publish.

These are ready to use.

    CurrentUserDep            app/modules/identity/api/dependencies.py
    RequireAnyRole            app/modules/authorization/dependencies.py
    RequirePermissions        app/modules/authorization/dependencies.py
    SessionDep                app/core/database.py
    IngestEventDep            app/modules/ingestion/api/dependencies.py

### Who is calling

CurrentUserDep gives you any logged in user. It answers 401 without a valid token.

    async def my_orders(user: CurrentUserDep):

To limit who may call, require a role. The user needs at least one of those listed, or gets 403.

    OrderWriter = Annotated[UserPrincipal, RequireAnyRole(Role.ADMIN, Role.MEMBER)]

Or require permissions. The user needs all of those listed.

    OrderWriter = Annotated[UserPrincipal, RequirePermissions(Permission.ORDERS_WRITE)]

Both check the token first, so you don't need CurrentUserDep as well. Permissions are usually the better choice, because you can change which roles have them in the WorkOS dashboard without changing code. Roles and permissions are listed in app/modules/authorization/domain/permissions.py and must also exist in WorkOS. A user only has a role if they belong to an organization.

### The database

SessionDep gives each request its own session.

    async def create(body: SomeRequest, session: SessionDep):

Nothing is saved until you commit. Anything not committed is rolled back when the request ends.

Workers have no request, so they open a session themselves.

    async with async_session() as session, session.begin():
        ...  # commits at the end, rolls back on an error

### Publishing

IngestEventDep gives you an object that publishes to Kafka. It is built in two steps.

    ProducerDep = Annotated[AIOKafkaProducer, Depends(kafka_producer, scope="lifespan")]

    def get_ingest_event(producer: ProducerDep) -> IngestEvent:
        publisher = KafkaEventPublisher(producer, get_settings().KAFKA_EVENTS_TOPIC)
        return IngestEvent(publisher)

The producer is opened once when the app starts and shared by every request. get_ingest_event runs per request and plugs it into IngestEvent.

### Testing

Because a route receives its dependencies, a test can swap them.

    app.dependency_overrides[get_current_user] = lambda: fake_user
    app.dependency_overrides[get_ingest_event] = lambda: IngestEvent(FakePublisher())

FakePublisher only needs an async publish(event) method. If your test client also runs startup, override database and kafka_producer too, or it will try to connect.

## Choosing how to write

Ask two questions. Does the caller need the change saved before you answer? Must something else happen afterwards?

    Saved now, nothing afterwards          just use SessionDep and commit
    Can be saved later                     publish with IngestEventDep
    Saved now, and something afterwards    outbox

For the receiving side, ask whether running the handler twice would do harm. If it would, and a unique key can't prevent it, use the inbox.

## Pattern 1: publish, then write

This is what orders does today.

    POST /api/orders -> Kafka -> worker -> orders table

The route publishes and answers 202.

    event = await ingest_event.execute(
        type=EventType.ORDER_PLACED,
        payload={"name": body.name, "amount": str(body.amount)},
        user_id=user.id,
    )

The handler writes the row, using the event id as the order id.

    insert(Order).values(id=event.id, ...).on_conflict_do_nothing(index_elements=[Order.id])

Kafka may deliver an event twice. The second insert does nothing, so no inbox is needed.

Use it when it is fine for the row to appear a moment later. The caller cannot read the order straight away. Sending the same request twice creates two orders.

## Pattern 2: transactions

To save several things together, add them to one session and commit once.

    session.add(order)
    session.add(order_history)
    await session.commit()

If anything fails before the commit, none of it is saved.

Commit in one place, usually the function that carries out the whole operation. A helper that commits on its own breaks the guarantee. Don't call other services while a transaction is open, since a slow one holds a database connection.

## Pattern 3: outbox and inbox

The rest of this document is an example that is not in the code yet. It saves the order during the request, then adds the amount to a running total for the user in the background.

    request  -> one transaction: order + outbox row
    relay    -> Kafka
    worker   -> one transaction: inbox row + total

Why not commit and then publish? A crash between the two would lose the event, and the total would be wrong for good. The outbox saves the event with the order, and the relay publishes it afterwards.

### 1. A new event type

In app/modules/ingestion/domain/event.py:

    class EventType(StrEnum):
        ORDER_PLACED = "order.placed"
        ORDER_SAVED = "order.saved"

### 2. A table for the totals

In orders/infrastructure/tables.py:

    class UserOrderTotal(Base):
        __tablename__ = "user_order_totals"

        user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
        total: Mapped[Decimal] = mapped_column(Numeric(14, 2))

It also needs a migration.

### 3. Save the order and the event together

In orders/application/order_service.py:

    async def save_order(session: AsyncSession, user_id: str, name: str, amount: Decimal) -> Order:
        event = Event(
            type=EventType.ORDER_SAVED,
            payload={"amount": str(amount)},
            user_id=user_id,
            key=user_id,
        )
        order = Order(id=event.id, name=name, amount=amount)
        session.add(order)
        add_to_outbox(session, event)  # does not commit
        await session.commit()         # both rows, or neither
        return order

The route calls it with SessionDep and can answer 201, because the order now exists.

    order = await save_order(session, user.id, body.name, body.amount)

add_to_outbox comes from app/modules/ingestion/infrastructure/outbox.py. The outbox relay is already running and publishes the row.

### 4. Count it once

Adding to a total is not safe to repeat, so the handler claims the event first.

    class OrderSavedHandler:
        async def handle(self, event: Event) -> None:
            amount = Decimal(event.payload["amount"])
            async with async_session() as session, session.begin():
                if not await claim(session, "order-totals", event.id):
                    return  # already counted

                statement = insert(UserOrderTotal).values(user_id=event.user_id, total=amount)
                await session.execute(
                    statement.on_conflict_do_update(
                        index_elements=[UserOrderTotal.user_id],
                        set_={"total": UserOrderTotal.total + amount},
                    )
                )

claim comes from app/modules/ingestion/infrastructure/inbox.py. It must use the same session as the work. If the work fails, the claim is rolled back with it and the event is tried again.

The insert here is sqlalchemy.dialects.postgresql.insert.

### 5. Register the handler

In app/workers/ingestion_worker.py:

    EventRouter({
        EventType.ORDER_PLACED: OrderPlacedHandler(),
        EventType.ORDER_SAVED: OrderSavedHandler(),
    })

Each type has one handler. If one event needs two things done, call both from that handler, each with its own name in claim.

Then restart the worker and relay.

## Adding a new module

1. Create the folders under app/modules, following orders.
2. Add the models, import them in migrations/env.py and write a migration.
3. Write the routes, using the dependencies above.
4. Add register(app) in module.py and call it from app/main.py.
5. If it handles events, add the type and register the handler in the worker.

# Kafka and events

This document explains how the app uses Kafka, what the outbox and inbox are for, and how to add your own events. Update it when the event pipeline changes.

## The short version

The API or another module puts an event in Kafka, and a separate process, the worker, reads it and runs a handler. The request that caused the event does not wait for the handler.

There are two ways into Kafka. The orders module publishes directly from the API, and the worker creates the row:

    POST /api/orders  ->  Kafka  ->  worker  ->  orders table

A module that changes the database when the event happens uses the outbox instead. It writes the event in the same transaction as its own change, and the outbox relay publishes it. Its handler uses the inbox table so that receiving an event twice does no harm.

    your service  ->  your tables + outbox       (one transaction)
    outbox relay  ->  Kafka
    worker        ->  inbox + handler's tables   (one transaction)

No module uses the outbox yet.

## Kafka basics

A broker is a Kafka server. It stores messages in topics, and each topic is split into partitions. A partition is a log that only grows at the end.

Every message has a key, and messages with the same key go to the same partition. Kafka keeps order within a partition, not across them.

An offset is a message's position in its partition. A consumer group records how far it has got by committing an offset, which means "the next one to read". Reading a message does not delete it. Messages are removed when they get too old or the topic gets too big.

Consumers in the same group share the partitions between them. Our topics have 3 partitions, so at most 3 workers can be busy at once.

Lag is the number of messages a group has not processed yet. It is the first thing to look at when events seem slow.

## KRaft

Kafka needs to keep track of its topics and which broker leads each partition. It used to rely on ZooKeeper for this. With KRaft, Kafka does it itself.

In development one container does both jobs, broker and controller. It is defined in deployment/compose.kafka.yaml. It has three listeners:

    localhost:9092   for programs on your machine
    kafka:19092      for other containers
    kafka:29093      for the controller, not for clients

A client that connects is told which address to use from then on, which is why your machine and the containers need different ones.

A second container, kafka-init, creates the topics and exits. Kafka is set not to create topics on its own, so a misspelled name fails.

## The topics

    ingestion.events.v1       all events
    ingestion.events.v1.dlq   messages that could not be processed

The second is the dead letter topic. The names, the bootstrap server and the consumer group come from the KAFKA_ settings in app/core/settings.py. All have defaults, so you only need them in .env to change them.

## What an event looks like

Events are JSON.

    {
      "type": "order.placed",
      "payload": {"order_id": 1, "total_cents": 500},
      "user_id": "user_01...",
      "key": "user_01...",
      "id": "0b6c...",
      "occurred_at": "2026-12-29T10:15:00+00:00"
    }

The id is what the inbox uses to spot a duplicate. The key decides the partition.

Old messages stay in Kafka, so treat this format as a contract. Adding a required field would make older messages unreadable.

## The outbox

Saving a change and publishing an event are writes to two different systems. No transaction covers both. If you save and then publish, a crash in between loses the event. If you publish first and the save fails, you have announced something that never happened.

So we only write to Postgres. add_to_outbox puts the event in the outbox table and does not commit. You commit it together with your own rows, and either both are saved or neither is.

The outbox relay then takes up to 100 unpublished rows in order, publishes each one and marks it with published_at. When there is nothing to send, it checks again after a second.

If publishing fails, the whole batch is rolled back and tried again. Some events in it may already be in Kafka, so they are sent twice.

Run only one relay. Two could publish one user's events out of order.

If Kafka is down, the API keeps accepting requests and events wait in the outbox. (The dev compose file still waits for Kafka before starting the API.)

## The inbox

An event can arrive more than once: the relay may send it again, and the worker may crash after doing the work but before committing the offset. This is called at-least-once delivery.

A handler calls claim at the start of its transaction. claim records the handler's name and the event id in the inbox table, and returns False if they are already there. Because it is the same transaction as the work, a failure removes the record too, and the event can be tried again.

The name is per handler, so two handlers can each process the same event once.

This only protects database work done in that transaction. Sending an email or calling another service can still happen twice.

## What the worker does with a message

It reads one message, decodes it and passes it to the handler for its type. The offset is committed only after that is finished.

- If the handler succeeds, the worker commits and moves on.
- If the message cannot be decoded, or has an unknown type, it goes straight to the dead letter topic.
- If the handler raises, the worker tries 3 times, waiting 1 and then 2 seconds. After that the message goes to the dead letter topic.
- If a type has no handler, the same 3 attempts are made before it is dead-lettered.
- If the database connection is lost, the worker stops without committing. Docker restarts it and it gets the message again.

A dead-lettered message keeps its key and value, and has an error header saying what went wrong.

## Orders

    POST /api/orders
    {"name": "Keyboard", "amount": "49.90"}

The caller needs a valid access token and the admin or member role. WorkOS only puts a role in the token for a user who belongs to an organization, so anyone else gets 403.

The route publishes an order.placed event with IngestEvent and answers 202 with the order_id. The row does not exist yet at that point. If Kafka cannot be reached the answer is 503 and nothing is saved.

The order id is the event id. If the message is delivered again, the handler's insert finds the id and does nothing, so orders does not need the inbox.

Orders has no database change to make in the request, so it does not use the outbox. The relay runs but has nothing to send.

The API now connects to Kafka when it starts, and will not start without it.

## Where the code is

    app/core/kafka.py                   the producer
    app/modules/orders                  the orders route, table and handler
    app/modules/ingestion/api           IngestEventDep, for routes that publish
    app/modules/ingestion/domain        Event, EventType and the two interfaces
    app/modules/ingestion/application   IngestEvent, ProcessEvent, EventRouter
    app/modules/ingestion/infrastructure
        tables.py                       outbox and inbox tables
        outbox.py                       add_to_outbox, publish_pending
        inbox.py                        claim
        serialization.py                encode and decode
        kafka_publisher.py              sends an event
        kafka_consumer.py               reads, retries, commits, dead-letters
    app/workers/outbox_relay.py         the relay process
    app/workers/ingestion_worker.py     the worker process

The domain folder says what the code needs: something that can publish an event, and something that can handle one. The infrastructure folder provides the Kafka versions. The exception is the outbox and inbox, which your module calls directly because they have to join your database transaction.

## Adding an event

Add the type to EventType in app/modules/ingestion/domain/event.py. Write a handler and register it in app/workers/ingestion_worker.py.

    EventRouter({EventType.ORDER_PLACED: OrderPlacedHandler()})

To publish from a route with no database change of its own, use IngestEventDep, as the orders route does.

If the request also changes the database, use the outbox, so that both are saved or neither is.

    session.add(row)
    add_to_outbox(session, Event(type=..., payload=..., user_id=user_id, key=user_id))
    await session.commit()

A handler that only inserts a row keyed by the event id is already safe to repeat. Any other handler claims the event in its own transaction first.

    async with async_session() as session, session.begin():
        if not await claim(session, "handler-name", event.id):
            return  # already done
        # do the work with the same session

New tables need a migration, and their module must be imported in migrations/env.py. Restart the worker and relay after changing code, as they don't reload.

## Running it

    ./scripts/dev.sh

This starts Postgres, Kafka, the API, the worker and the outbox relay, after running the migrations.

To follow the two processes:

    docker compose --env-file .env -f deployment/compose.dev.yaml logs -f worker outbox-relay

To see the worker's offsets and lag:

    docker compose --env-file .env -f deployment/compose.dev.yaml exec kafka \
      /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:19092 \
      --describe --group ingestion-worker

To read the dead letter topic, with the errors:

    docker compose --env-file .env -f deployment/compose.dev.yaml exec kafka \
      /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:19092 \
      --topic ingestion.events.v1.dlq --from-beginning \
      --formatter-property print.headers=true

## What is missing

- Nothing replays dead-lettered messages. Someone has to look and decide.
- The outbox and inbox tables grow forever. Old rows need a cleanup job. Keep inbox rows for longer than Kafka keeps messages, or a replay could apply an event twice.
- A row the relay cannot publish, for example one whose type was removed from EventType, blocks everything behind it.
- There are no tests for the pipeline.

## Before production

The development setup is one broker with one copy of the data, and no encryption or login.

A production setup usually has at least 3 brokers and 3 controllers, or a managed service. Each partition is copied 3 times, with min.insync.replicas set to 2, so one broker can fail without losing data. Connections use TLS and authentication. Topics are created by infrastructure code, and someone is alerted on consumer lag and on anything arriving in the dead letter topic.

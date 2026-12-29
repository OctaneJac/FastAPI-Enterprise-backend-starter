# FastAPI Enterprise Boilerplate

A starting point for FastAPI backends, with login, permissions and event processing already wired up. A small orders module shows how the pieces fit together.

## Design choices

- **Auth is opinionated.** WorkOS owns users, passwords and sessions. The API verifies access tokens and checks roles or permissions.
- **Event driven.** Kafka carries events to background workers, with a dead letter topic for failures. An outbox and inbox are ready for work that touches both the database and Kafka.
- **Async first.** Requests, database access and Kafka all use asyncio.
- **Organised by business area.** Each feature lives in its own folder under `app/modules`.

## Tech

Python 3.12+, FastAPI, PostgreSQL with SQLAlchemy and Alembic, Kafka (KRaft) with aiokafka, WorkOS, and Docker Compose.

## Getting started

You need Docker and a [WorkOS](https://workos.com) environment with email and password login turned on.

```sh
cp .env.example .env
```

In `.env`, set `WORKOS_API_KEY` and `WORKOS_CLIENT_ID`. Then start everything:

```sh
./scripts/dev.sh
```

This runs the migrations and starts Postgres, Kafka, the API, the event worker and the outbox relay. The API is at http://localhost:8000, with interactive docs at http://localhost:8000/docs.

The API reloads when you change code. The worker and relay need a restart.

## Try it

Sign up, then log in. WorkOS may ask you to verify your email first.

```sh
curl -X POST localhost:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "a-strong-password"}'

curl -X POST localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com", "password": "a-strong-password"}'
```

Creating an order needs the `admin` or `member` role. In the WorkOS dashboard, add your user to an organization, then log in again.

```sh
curl -X POST localhost:8000/api/orders \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"name": "Keyboard", "amount": "49.90"}'
```

The API answers `202` straight away, and the worker saves the order.

## Layout

```
app/
  core/        settings, database, Kafka
  modules/     identity, authorization, ingestion, orders
  workers/     event worker, outbox relay
deployment/    Compose files and Dockerfile
migrations/    Alembic
docs/
```

## Docs

- [Authentication and identity](docs/authentication-and-identity.md)
- [Kafka and events](docs/kafka-and-events.md)
- [Building business modules](docs/building-business-modules.md)

This setup is for development. Kafka runs as a single broker with no encryption or login.

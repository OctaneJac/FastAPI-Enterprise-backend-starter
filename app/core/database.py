"""Async database engine, session factory and FastAPI session dependency."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.core.settings import get_settings

settings = get_settings()

# URL.create escapes special characters in the password; an f-string would not.
database_url = URL.create(
    drivername="postgresql+asyncpg",
    username=settings.POSTGRES_USER,
    password=settings.POSTGRES_PASSWORD,
    host=settings.POSTGRES_SERVER,
    port=settings.POSTGRES_PORT,
    database=settings.POSTGRES_DB,
)

# Creating the engine does not connect; connections open on first use.
# Pool limits are per process: workers * (pool_size + max_overflow) must stay
# below Postgres' max_connections (100 by default).
engine = create_async_engine(
    database_url,
    pool_size=10,
    max_overflow=10,
    pool_timeout=10,  # seconds to wait for a free connection before raising
    pool_recycle=300,  # replace connections older than 5 minutes
    pool_pre_ping=True,  # detect connections dropped by a restart or failover
    connect_args={
        "timeout": 10,  # seconds to establish a connection
        "command_timeout": 30,  # seconds before a running query is cancelled
        "server_settings": {"application_name": settings.APP_NAME},
    },
)

class Base(DeclarativeBase):
    """Parent of every ORM model; Base.metadata lists their tables."""
    
async_session = async_sessionmaker(engine, expire_on_commit=False)

async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield one session per request.

    Callers commit explicitly; anything uncommitted is rolled back on close.
    """
    async with async_session() as session:
        yield session

SessionDep = Annotated[AsyncSession, Depends(get_session)]
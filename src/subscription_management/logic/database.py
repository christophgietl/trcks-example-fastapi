from contextlib import closing
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from subscription_management.data_structures.models import create_all_tables

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from sqlalchemy.engine.interfaces import DBAPIConnection

__docformat__ = "google"


def _enable_foreign_keys(engine: AsyncEngine) -> None:
    if not event.contains(
        engine.sync_engine, "connect", _enable_foreign_keys_for_connection
    ):
        event.listen(engine.sync_engine, "connect", _enable_foreign_keys_for_connection)


def _enable_foreign_keys_for_connection(connection: DBAPIConnection, _: object) -> None:
    with closing(connection.cursor()) as cursor:
        cursor.execute("PRAGMA foreign_keys=ON")


async def create_and_initialize_async_engine(url: str) -> AsyncEngine:
    engine = create_async_engine(url, echo=True)
    _enable_foreign_keys(engine)
    await create_all_tables(engine)
    return engine


def create_async_session(engine: AsyncEngine) -> AsyncSession:
    return AsyncSession(engine, expire_on_commit=False)


async def get_async_engine() -> AsyncGenerator[AsyncEngine]:  # pragma: no cover
    engine = await create_and_initialize_async_engine(
        "sqlite+aiosqlite:///database.sqlite3"
    )
    try:
        yield engine
    finally:
        await engine.dispose()


async def get_async_session(engine: AsyncEngineDep) -> AsyncGenerator[AsyncSession]:
    """Manages the complete lifecycle of the `AsyncSession`.

    See: https://docs.sqlalchemy.org/en/20/orm/session_basics.html#when-do-i-construct-a-session-when-do-i-commit-it-and-when-do-i-close-it
    """
    async with create_async_session(engine) as session, session.begin():
        yield session


type AsyncEngineDep = Annotated[
    AsyncEngine, Depends(get_async_engine, scope="lifespan")
]
type AsyncSessionDep = Annotated[
    AsyncSession, Depends(get_async_session, scope="function")
]

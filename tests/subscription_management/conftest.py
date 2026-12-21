from typing import TYPE_CHECKING

import pytest

from subscription_management.logic.database import (
    create_and_initialize_async_engine,
    create_async_session,
)
from subscription_management.testing.helpers import DatabaseHelper

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from pathlib import Path

    from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession


@pytest.fixture
def _database_url(tmp_path: Path) -> str:
    file = tmp_path / "database.sqlite3"
    return f"sqlite+aiosqlite:///{file}"


@pytest.fixture
async def database_helper(session: AsyncSession) -> DatabaseHelper:
    return DatabaseHelper(session)


@pytest.fixture
async def engine(_database_url: str) -> AsyncGenerator[AsyncEngine]:
    engine = await create_and_initialize_async_engine(_database_url)
    await engine.dispose()  # makes the tests start with new and unused connections
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession]:
    async with create_async_session(engine) as session:
        yield session

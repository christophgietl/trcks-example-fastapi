from typing import TYPE_CHECKING

import pytest
from asgi_lifespan import LifespanManager
from httpx2 import ASGITransport, AsyncClient

from subscription_management.logic.database import get_async_engine
from subscription_management.logic.main import app

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable, Generator

    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import AsyncEngine

__docformat__ = "google"

_NO_OVERRIDE = sentinel("_NO_OVERRIDE")


@pytest.fixture
def _app(engine: AsyncEngine) -> Generator[FastAPI]:
    """Set up the database for `app` and yield `app`."""
    old_override: Callable[..., object] | _NO_OVERRIDE = app.dependency_overrides.get(
        get_async_engine, _NO_OVERRIDE
    )
    app.dependency_overrides[get_async_engine] = lambda: engine
    try:
        yield app
    finally:
        if old_override is _NO_OVERRIDE:
            _ = app.dependency_overrides.pop(get_async_engine, None)
        else:
            app.dependency_overrides[get_async_engine] = old_override


@pytest.fixture
async def client(_app: FastAPI) -> AsyncGenerator[AsyncClient]:
    async with LifespanManager(_app) as manager:
        transport = ASGITransport(manager.app)
        async with AsyncClient(
            base_url="http://test", follow_redirects=True, transport=transport
        ) as client:
            yield client

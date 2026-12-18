from typing import TYPE_CHECKING

import pytest
from asgi_lifespan import LifespanManager
from httpx2 import ASGITransport, AsyncClient

from subscription_management.logic.database import get_async_engine
from subscription_management.logic.main import create_app

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from sqlalchemy.ext.asyncio import AsyncEngine

__docformat__ = "google"


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncGenerator[AsyncClient]:
    app = create_app(dependency_overrides={get_async_engine: lambda: engine})
    async with LifespanManager(app) as manager:
        transport = ASGITransport(manager.app)
        async with AsyncClient(
            base_url="http://test", follow_redirects=True, transport=transport
        ) as client:
            yield client

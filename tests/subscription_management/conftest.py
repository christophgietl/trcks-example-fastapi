from decimal import Decimal
from typing import TYPE_CHECKING, Final
from uuid import uuid7

import pytest

from subscription_management.data_structures.domain.product import Product
from subscription_management.data_structures.domain.subscription import (
    SubscriptionWithUserIdAndProductId,
)
from subscription_management.data_structures.domain.user import User
from subscription_management.logic.database import (
    create_and_initialize_async_engine,
    create_async_session,
)
from subscription_management.testing.helpers import (
    insert_products,
    insert_subscriptions,
    insert_users,
)

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from pathlib import Path

    from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

    from subscription_management.data_structures.domain.product import ProductStatus
    from subscription_management.testing.helpers import (
        ProductFactory,
        SubscriptionFactory,
        UserFactory,
    )

_DEFAULT_MONTHLY_FEE_IN_EUROS: Final[Decimal] = Decimal("9.99")


@pytest.fixture
def _database_url(tmp_path: Path) -> str:
    file = tmp_path / "database.sqlite3"
    return f"sqlite+aiosqlite:///{file}"


@pytest.fixture
async def engine(_database_url: str) -> AsyncGenerator[AsyncEngine]:
    engine = await create_and_initialize_async_engine(_database_url)
    await engine.dispose()  # makes the tests start with new and unused connections
    yield engine
    await engine.dispose()


@pytest.fixture
async def product_factory(session: AsyncSession) -> ProductFactory:
    async def create_product(
        *,
        monthly_fee_in_euros: Decimal = _DEFAULT_MONTHLY_FEE_IN_EUROS,
        name: str = "Product 1",
        status: ProductStatus = "published",
    ) -> Product:
        product = Product(
            id=uuid7(),
            monthly_fee_in_euros=monthly_fee_in_euros,
            name=name,
            status=status,
        )
        await insert_products(session, product)
        return product

    return create_product


@pytest.fixture
async def session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession]:
    async with create_async_session(engine) as session:
        yield session


@pytest.fixture
async def subscription_factory(session: AsyncSession) -> SubscriptionFactory:
    async def create_subscription(
        *,
        is_active: bool = True,
        product: Product,
        user: User,
    ) -> SubscriptionWithUserIdAndProductId:
        subscription = SubscriptionWithUserIdAndProductId(
            id=uuid7(),
            is_active=is_active,
            user_id=user.id,
            product_id=product.id,
        )
        await insert_subscriptions(session, subscription)
        return subscription

    return create_subscription


@pytest.fixture
async def user_factory(session: AsyncSession) -> UserFactory:
    async def create_user(*, email: str) -> User:
        user = User(id=uuid7(), email=email)
        await insert_users(session, user)
        return user

    return create_user

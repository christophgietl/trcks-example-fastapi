from typing import TYPE_CHECKING

import pytest

from subscription_management.data_structures.domain.subscription_error import (
    SubscriptionWithIdDoesNotExistError,
)
from subscription_management.logic.repositories.product_repository import (
    ProductRepository,
)
from subscription_management.logic.repositories.subscription_repository import (
    SubscriptionRepository,
)
from subscription_management.logic.repositories.user_repository import UserRepository
from subscription_management.testing.helpers import (
    make_product,
    make_subscription,
    make_user,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.testing.helpers import DatabaseHelper


class TestSubscriptionRepository:
    @pytest.fixture
    def repository(self, session: AsyncSession) -> SubscriptionRepository:
        return SubscriptionRepository(
            session, ProductRepository(session), UserRepository(session)
        )

    async def test_update_subscription_returns_failure_for_nonexistent_id(
        self,
        repository: SubscriptionRepository,
        database_helper: DatabaseHelper,
    ) -> None:
        product = make_product()
        await database_helper.insert_products(product)
        user = make_user()
        await database_helper.insert_users(user)

        nonexistent_subscription = make_subscription(
            product_id=product.id, user_id=user.id
        )
        result = await repository.update_subscription(nonexistent_subscription)

        assert result == (
            "failure",
            SubscriptionWithIdDoesNotExistError(id=nonexistent_subscription.id),
        )

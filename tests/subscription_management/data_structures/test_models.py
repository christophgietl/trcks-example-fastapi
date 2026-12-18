from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from sqlalchemy.exc import IntegrityError

from subscription_management.data_structures.models import SubscriptionModel, UserModel
from subscription_management.testing.helpers import select_subscriptions

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.testing.helpers import (
        ProductFactory,
        SubscriptionFactory,
        UserFactory,
    )


class TestSubscriptionModel:
    async def test_foreign_key_relationships_are_validated_on_insert(
        self,
        product_factory: ProductFactory,
        session: AsyncSession,
    ) -> None:
        product = await product_factory()

        subscription_model_with_nonexistent_user = SubscriptionModel(
            id=uuid7(),
            is_active=True,
            product_id=product.id,
            user_id=uuid7(),
        )
        with pytest.raises(IntegrityError):
            async with session.begin():
                session.add(subscription_model_with_nonexistent_user)

    async def test_subscriptions_are_deleted_on_user_deletion(
        self,
        product_factory: ProductFactory,
        session: AsyncSession,
        subscription_factory: SubscriptionFactory,
        user_factory: UserFactory,
    ) -> None:
        product = await product_factory()
        user = await user_factory(email="user@example.com")
        _ = await subscription_factory(product=product, user=user)

        async with session.begin():
            user_model = await session.get(UserModel, user.id)
            assert user_model is not None
            await session.delete(user_model)

        subscriptions = await select_subscriptions(session)
        assert subscriptions == ()

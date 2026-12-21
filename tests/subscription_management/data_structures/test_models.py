from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from sqlalchemy.exc import IntegrityError

from subscription_management.data_structures.models import SubscriptionModel, UserModel
from subscription_management.testing.helpers import (
    make_product,
    make_subscription,
    make_user,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.testing.helpers import DatabaseHelper


class TestSubscriptionModel:
    async def test_foreign_key_relationships_are_validated_on_insert(
        self, database_helper: DatabaseHelper, session: AsyncSession
    ) -> None:
        product = make_product()
        await database_helper.insert_products(product)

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
        self, database_helper: DatabaseHelper, session: AsyncSession
    ) -> None:
        product = make_product()
        await database_helper.insert_products(product)
        user = make_user()
        await database_helper.insert_users(user)
        await database_helper.insert_subscriptions(
            make_subscription(product_id=product.id, user_id=user.id)
        )

        async with session.begin():
            user_model = await session.get(UserModel, user.id)
            assert user_model is not None
            await session.delete(user_model)

        subscriptions = await database_helper.select_subscriptions()
        assert subscriptions == ()

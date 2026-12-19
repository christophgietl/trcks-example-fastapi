from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from sqlalchemy.exc import IntegrityError

from subscription_management.data_structures.models import SubscriptionModel, UserModel
from subscription_management.testing.helpers import (
    insert_products,
    insert_subscriptions,
    insert_users,
    make_product,
    make_subscription,
    make_user,
    select_subscriptions,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class TestSubscriptionModel:
    async def test_foreign_key_relationships_are_validated_on_insert(
        self, session: AsyncSession
    ) -> None:
        product = make_product(name="Product 1")
        await insert_products(session, product)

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
        self, session: AsyncSession
    ) -> None:
        product = make_product(name="Product 1")
        await insert_products(session, product)
        user = make_user()
        await insert_users(session, user)
        subscription = make_subscription(product_id=product.id, user_id=user.id)
        await insert_subscriptions(session, subscription)

        async with session.begin():
            user_model = await session.get(UserModel, user.id)
            assert user_model is not None
            await session.delete(user_model)

        subscriptions = await select_subscriptions(session)
        assert subscriptions == ()

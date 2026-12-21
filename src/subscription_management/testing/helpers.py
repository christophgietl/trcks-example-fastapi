"""Testing helper module as recommended by the pytest documentation.

See Also:
    https://docs.pytest.org/en/9.0.x/explanation/pythonpath.html#import-modes
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, final
from uuid import uuid7

from subscription_management.data_structures.domain.product import Product
from subscription_management.data_structures.domain.subscription import (
    SubscriptionWithUserIdAndProductId,
)
from subscription_management.data_structures.domain.user import User
from subscription_management.logic.repositories.product_repository import (
    ProductRepository,
)
from subscription_management.logic.repositories.subscription_repository import (
    SubscriptionRepository,
)
from subscription_management.logic.repositories.user_repository import UserRepository

if TYPE_CHECKING:
    from collections.abc import Iterable
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.data_structures.domain.product import ProductStatus
    from subscription_management.data_structures.domain.subscription import (
        SubscriptionWithProduct,
    )
    from subscription_management.data_structures.domain.user import (
        UserWithSubscriptionsWithProducts,
    )

__docformat__ = "google"

_DEFAULT_MONTHLY_FEE_IN_EUROS = Decimal("9.99")


def _to_json_document_with_sorted_keys(obj: object) -> str:
    return json.dumps(obj, sort_keys=True)


def make_product(
    *,
    id_: UUID | None = None,
    monthly_fee_in_euros: Decimal = _DEFAULT_MONTHLY_FEE_IN_EUROS,
    name: str = "Test Product",
    status: ProductStatus = "published",
) -> Product:
    return Product(
        id=id_ or uuid7(),
        monthly_fee_in_euros=monthly_fee_in_euros,
        name=name,
        status=status,
    )


def make_subscription(
    *,
    id_: UUID | None = None,
    is_active: bool = True,
    product_id: UUID | None = None,
    user_id: UUID | None = None,
) -> SubscriptionWithUserIdAndProductId:
    return SubscriptionWithUserIdAndProductId(
        id=id_ or uuid7(),
        is_active=is_active,
        user_id=user_id or uuid7(),
        product_id=product_id or uuid7(),
    )


def make_user(*, id_: UUID | None = None, email: str = "user@example.com") -> User:
    return User(id=id_ or uuid7(), email=email)


def sort_by_json_representation(objects: Iterable[object]) -> list[object]:
    return sorted(objects, key=_to_json_document_with_sorted_keys)


@final
@dataclass(frozen=True, slots=True)
class DatabaseHelper:
    _session: AsyncSession

    def _make_subscription_repository(self) -> SubscriptionRepository:
        return SubscriptionRepository(
            self._session,
            ProductRepository(self._session),
            UserRepository(self._session),
        )

    async def insert_products(self, *products: Product) -> None:
        async with self._session.begin():
            product_repository = ProductRepository(self._session)
            for product in products:
                result = await product_repository.create_product(product)
                assert result[0] == "success", result

    async def insert_subscriptions(
        self, *subscriptions: SubscriptionWithUserIdAndProductId
    ) -> None:
        async with self._session.begin():
            subscription_repository = self._make_subscription_repository()
            for subscription in subscriptions:
                result = await subscription_repository.create_subscription(subscription)
                assert result[0] == "success", result

    async def insert_users(self, *users: User) -> None:
        async with self._session.begin():
            user_repository = UserRepository(self._session)
            for user in users:
                result = await user_repository.create_user(user)
                assert result[0] == "success", result

    async def select_products(self) -> tuple[Product, ...]:
        async with self._session.begin():
            product_repository = ProductRepository(self._session)
            return await product_repository.read_products()

    async def select_subscriptions(self) -> tuple[SubscriptionWithProduct, ...]:
        async with self._session.begin():
            subscription_repository = self._make_subscription_repository()
            return await subscription_repository.read_subscriptions_with_products()

    async def select_users(self) -> tuple[UserWithSubscriptionsWithProducts, ...]:
        async with self._session.begin():
            user_repository = UserRepository(self._session)
            return await user_repository.read_users_with_subscriptions()

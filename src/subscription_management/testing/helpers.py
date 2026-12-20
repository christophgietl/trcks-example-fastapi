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


def make_product_repository(session: AsyncSession) -> ProductRepository:
    return ProductRepository(_session=session)


def make_subscription(
    *,
    user_id: UUID,
    product_id: UUID,
    id_: UUID | None = None,
    is_active: bool = True,
) -> SubscriptionWithUserIdAndProductId:
    return SubscriptionWithUserIdAndProductId(
        id=id_ or uuid7(),
        is_active=is_active,
        user_id=user_id,
        product_id=product_id,
    )


def make_subscription_repository(session: AsyncSession) -> SubscriptionRepository:
    return SubscriptionRepository(
        _session=session,
        _product_repository=make_product_repository(session),
        _user_repository=make_user_repository(session),
    )


def make_user(*, id_: UUID | None = None, email: str = "user@example.com") -> User:
    return User(id=id_ or uuid7(), email=email)


def make_user_repository(session: AsyncSession) -> UserRepository:
    return UserRepository(_session=session)


def sort_by_json_representation(objects: Iterable[object]) -> list[object]:
    return sorted(objects, key=_to_json_document_with_sorted_keys)


@final
@dataclass(frozen=True, kw_only=True, slots=True)
class Database:
    _session: AsyncSession

    async def insert_products(self, *products: Product) -> None:
        async with self._session.begin():
            product_repository = make_product_repository(self._session)
            for product in products:
                result = await product_repository.create_product(product)
                assert result[0] == "success", result

    async def insert_subscriptions(
        self, *subscriptions: SubscriptionWithUserIdAndProductId
    ) -> None:
        async with self._session.begin():
            subscription_repository = make_subscription_repository(self._session)
            for subscription in subscriptions:
                result = await subscription_repository.create_subscription(subscription)
                assert result[0] == "success", result

    async def insert_users(self, *users: User) -> None:
        async with self._session.begin():
            user_repository = make_user_repository(self._session)
            for user in users:
                result = await user_repository.create_user(user)
                assert result[0] == "success", result

    async def select_products(self) -> tuple[Product, ...]:
        async with self._session.begin():
            product_repository = make_product_repository(self._session)
            return await product_repository.read_products()

    async def select_subscriptions(self) -> tuple[SubscriptionWithProduct, ...]:
        async with self._session.begin():
            subscription_repository = make_subscription_repository(self._session)
            return await subscription_repository.read_subscriptions()

    async def select_users(self) -> tuple[UserWithSubscriptionsWithProducts, ...]:
        async with self._session.begin():
            user_repository = make_user_repository(self._session)
            return await user_repository.read_users()

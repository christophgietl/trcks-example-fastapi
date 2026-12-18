"""Testing helper module as recommended by the pytest documentation.

See Also:
    https://docs.pytest.org/en/9.0.x/explanation/pythonpath.html#import-modes
"""

from typing import TYPE_CHECKING

from subscription_management.data_structures.domain.user import (
    User,
    UserWithSubscriptionsWithProducts,
)
from subscription_management.logic.repositories.product_repository import (
    ProductRepository,
)
from subscription_management.logic.repositories.subscription_repository import (
    SubscriptionRepository,
)
from subscription_management.logic.repositories.user_repository import UserRepository

if TYPE_CHECKING:
    from collections.abc import Iterable
    from decimal import Decimal
    from typing import Protocol

    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.data_structures.domain.product import (
        Product,
        ProductStatus,
    )
    from subscription_management.data_structures.domain.subscription import (
        SubscriptionWithProduct,
        SubscriptionWithUserIdAndProductId,
    )

    class ProductFactory(Protocol):
        async def __call__(
            self,
            *,
            monthly_fee_in_euros: Decimal = ...,
            name: str = ...,
            status: ProductStatus = ...,
        ) -> Product: ...

    class SubscriptionFactory(Protocol):
        async def __call__(
            self,
            *,
            is_active: bool = ...,
            product: Product,
            user: User,
        ) -> SubscriptionWithUserIdAndProductId: ...

    class UserFactory(Protocol):
        async def __call__(self, *, email: str) -> User: ...


__docformat__ = "google"

type _JsonObject = dict[str, object]


def _get_id(json_object: _JsonObject) -> str:
    return str(json_object["id"])


async def insert_products(session: AsyncSession, *products: Product) -> None:
    async with session.begin():
        product_repository = make_product_repository(session)
        for product in products:
            result = await product_repository.create_product(product)
            assert result[0] == "success", result


async def insert_subscriptions(
    session: AsyncSession, *subscriptions: SubscriptionWithUserIdAndProductId
) -> None:
    async with session.begin():
        subscription_repository = make_subscription_repository(session)
        for subscription in subscriptions:
            result = await subscription_repository.create_subscription(subscription)
            assert result[0] == "success", result


async def insert_users(session: AsyncSession, *users: User) -> None:
    async with session.begin():
        user_repository = make_user_repository(session)
        for user in users:
            result = await user_repository.create_user(user)
            assert result[0] == "success", result


def make_product_repository(session: AsyncSession) -> ProductRepository:
    return ProductRepository(_session=session)


def make_subscription_repository(session: AsyncSession) -> SubscriptionRepository:
    return SubscriptionRepository(
        _session=session,
        _product_repository=make_product_repository(session),
        _user_repository=make_user_repository(session),
    )


def make_user_repository(session: AsyncSession) -> UserRepository:
    return UserRepository(_session=session)


async def select_products(session: AsyncSession) -> tuple[Product, ...]:
    async with session.begin():
        product_repository = make_product_repository(session)
        return await product_repository.read_products()


async def select_subscriptions(
    session: AsyncSession,
) -> tuple[SubscriptionWithProduct, ...]:
    async with session.begin():
        subscription_repository = make_subscription_repository(session)
        return await subscription_repository.read_subscriptions()


async def select_users(
    session: AsyncSession,
) -> tuple[UserWithSubscriptionsWithProducts, ...]:
    async with session.begin():
        user_repository = make_user_repository(session)
        return await user_repository.read_users()


def sorted_by_id(json_objects: Iterable[_JsonObject]) -> list[_JsonObject]:
    return sorted(json_objects, key=_get_id)


def to_product_creation_request_json(product: Product) -> _JsonObject:
    return {"id": str(product.id)} | to_product_update_request_json(product)


def to_product_response_json(product: Product) -> _JsonObject:
    # The product create-request and response bodies currently have an identical
    # shape (both `PostProductRequest` and `ProductResponse` include `id` plus the
    # same attributes), so the response helper reuses the creation-request helper.
    # If a response-only field is ever added, split these into independent helpers.
    return to_product_creation_request_json(product)


def to_product_update_request_json(product: Product) -> _JsonObject:
    return {
        "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
        "name": product.name,
        "status": product.status,
    }


def to_subscription_creation_request_json(
    subscription: SubscriptionWithUserIdAndProductId,
) -> _JsonObject:
    return {"id": str(subscription.id)} | to_subscription_update_request_json(
        subscription
    )


def to_subscription_response_json(
    subscription: SubscriptionWithProduct | SubscriptionWithUserIdAndProductId,
    product: Product,
) -> _JsonObject:
    return {
        "id": str(subscription.id),
        "is_active": subscription.is_active,
        "product": to_product_response_json(product),
    }


def to_subscription_update_request_json(
    subscription: SubscriptionWithUserIdAndProductId,
) -> _JsonObject:
    return {
        "is_active": subscription.is_active,
        "user_id": str(subscription.user_id),
        "product_id": str(subscription.product_id),
    }


def to_user_creation_request_json(user: User) -> _JsonObject:
    return {"id": str(user.id), "email": user.email}


def to_user_response_json(
    user: User | UserWithSubscriptionsWithProducts,
) -> _JsonObject:
    subscriptions = (
        user.subscriptions_with_products
        if isinstance(user, UserWithSubscriptionsWithProducts)
        else ()
    )
    return {
        "id": str(user.id),
        "email": user.email,
        "subscriptions": [
            to_subscription_response_json(subscription, subscription.product)
            for subscription in subscriptions
        ],
    }

from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from fastapi import status

from subscription_management.data_structures.domain.subscription import (
    SubscriptionWithProduct,
    SubscriptionWithUserIdAndProductId,
)
from subscription_management.testing.helpers import (
    select_subscriptions,
    sorted_by_id,
    to_subscription_creation_request_json,
    to_subscription_response_json,
    to_subscription_update_request_json,
)

if TYPE_CHECKING:
    from httpx2 import AsyncClient
    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.data_structures.domain.product import ProductStatus
    from subscription_management.testing.helpers import (
        ProductFactory,
        SubscriptionFactory,
        UserFactory,
    )


async def test_create_subscription_adds_subscription_to_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    users = (
        await user_factory(email="user1@example.com"),
        await user_factory(email="user2@example.com"),
    )
    subscription = await subscription_factory(product=product, user=users[0])

    new_subscription = SubscriptionWithUserIdAndProductId(
        id=uuid7(),
        is_active=True,
        user_id=users[1].id,
        product_id=product.id,
    )
    response = await client.post(
        "/subscriptions/",
        json=to_subscription_creation_request_json(new_subscription),
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == to_subscription_response_json(new_subscription, product)

    subscriptions_in_database = await select_subscriptions(session)
    assert frozenset(subscriptions_in_database) == frozenset(
        (
            SubscriptionWithProduct(
                id=subscription.id, is_active=subscription.is_active, product=product
            ),
            SubscriptionWithProduct(
                id=new_subscription.id,
                is_active=new_subscription.is_active,
                product=product,
            ),
        )
    )


@pytest.mark.parametrize("product_status", ["draft", "deprecated"])
async def test_create_subscription_for_non_published_product_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    product_status: ProductStatus,
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1", status=product_status)
    user = await user_factory(email="user@example.com")

    new_subscription = SubscriptionWithUserIdAndProductId(
        id=uuid7(),
        is_active=True,
        user_id=user.id,
        product_id=product.id,
    )
    response = await client.post(
        "/subscriptions/",
        json=to_subscription_creation_request_json(new_subscription),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with ID {product.id} is in {product_status} status."
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == ()


async def test_create_subscription_with_existing_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    users = (
        await user_factory(email="user1@example.com"),
        await user_factory(email="user2@example.com"),
    )
    subscription = await subscription_factory(product=product, user=users[0])

    conflicting_subscription = SubscriptionWithUserIdAndProductId(
        id=subscription.id,
        is_active=False,
        user_id=users[1].id,
        product_id=product.id,
    )
    response = await client.post(
        "/subscriptions/",
        json=to_subscription_creation_request_json(conflicting_subscription),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Subscription with ID {subscription.id} already exists."
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_create_subscription_with_nonexistent_user_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    _ = await user_factory(email="user@example.com")

    subscription_with_nonexistent_user = SubscriptionWithUserIdAndProductId(
        id=uuid7(),
        is_active=True,
        user_id=uuid7(),
        product_id=product.id,
    )
    response = await client.post(
        "/subscriptions/",
        json=to_subscription_creation_request_json(subscription_with_nonexistent_user),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"User with ID {subscription_with_nonexistent_user.user_id} does not exist."
        )
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == ()


async def test_create_subscription_with_nonexistent_product_fails(
    client: AsyncClient,
    session: AsyncSession,
    user_factory: UserFactory,
) -> None:
    user = await user_factory(email="user@example.com")

    subscription_with_nonexistent_product = SubscriptionWithUserIdAndProductId(
        id=uuid7(),
        is_active=True,
        user_id=user.id,
        product_id=uuid7(),
    )
    response = await client.post(
        "/subscriptions/",
        json=to_subscription_creation_request_json(
            subscription_with_nonexistent_product
        ),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"Product with ID {subscription_with_nonexistent_product.product_id} "
            "does not exist."
        )
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == ()


async def test_delete_subscription_removes_subscription_from_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    users = (
        await user_factory(email="user1@example.com"),
        await user_factory(email="user2@example.com"),
    )
    subscriptions = (
        await subscription_factory(product=product, user=users[0]),
        await subscription_factory(is_active=False, product=product, user=users[1]),
    )

    response = await client.delete(f"/subscriptions/{subscriptions[0].id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscriptions[1].id,
            is_active=subscriptions[1].is_active,
            product=product,
        ),
    )


async def test_delete_subscription_with_nonexistent_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=product, user=user)

    nonexistent_subscription_id = uuid7()
    response = await client.delete(f"/subscriptions/{nonexistent_subscription_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription_id} does not exist."
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_read_subscriptions_returns_all_subscriptions(
    client: AsyncClient,
    product_factory: ProductFactory,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    products = (
        await product_factory(name="Product 1"),
        await product_factory(name="Product 2"),
    )
    users = (
        await user_factory(email="user1@example.com"),
        await user_factory(email="user2@example.com"),
    )
    subscriptions = (
        await subscription_factory(product=products[0], user=users[0]),
        await subscription_factory(is_active=False, product=products[1], user=users[1]),
    )

    response = await client.get("/subscriptions/")

    assert response.status_code == status.HTTP_200_OK
    assert sorted_by_id(response.json()) == sorted_by_id(
        (
            to_subscription_response_json(subscriptions[0], products[0]),
            to_subscription_response_json(subscriptions[1], products[1]),
        )
    )


async def test_read_subscriptions_returns_empty_list_when_no_subscriptions(
    client: AsyncClient,
) -> None:
    response = await client.get("/subscriptions/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


async def test_read_subscription_by_id_returns_subscription(
    client: AsyncClient,
    product_factory: ProductFactory,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=product, user=user)

    response = await client.get(f"/subscriptions/{subscription.id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_subscription_response_json(subscription, product)


async def test_read_subscription_by_id_returns_404_when_subscription_does_not_exist(
    client: AsyncClient,
) -> None:
    nonexistent_subscription_id = uuid7()
    response = await client.get(f"/subscriptions/{nonexistent_subscription_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription_id} does not exist."
    }


async def test_update_subscription_updates_subscription_in_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    products = (
        await product_factory(name="Product 1"),
        await product_factory(name="Product 2"),
    )
    users = (
        await user_factory(email="user1@example.com"),
        await user_factory(email="user2@example.com"),
    )
    subscription = await subscription_factory(product=products[0], user=users[0])

    updated_subscription = SubscriptionWithUserIdAndProductId(
        id=subscription.id,
        is_active=False,
        user_id=users[1].id,
        product_id=products[1].id,
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json=to_subscription_update_request_json(updated_subscription),
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_subscription_response_json(
        updated_subscription, products[1]
    )

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=updated_subscription.id,
            is_active=updated_subscription.is_active,
            product=products[1],
        ),
    )


@pytest.mark.parametrize("product_status", ["draft", "deprecated"])
async def test_update_subscription_to_non_published_product_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    product_status: ProductStatus,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    published_product = await product_factory(name="Published Product")
    non_published_product = await product_factory(
        name="Non-Published Product", status=product_status
    )
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=published_product, user=user)

    subscription_update = SubscriptionWithUserIdAndProductId(
        id=subscription.id,
        is_active=False,
        user_id=user.id,
        product_id=non_published_product.id,
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json=to_subscription_update_request_json(subscription_update),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {non_published_product.id} is in {product_status} status."
        )
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id,
            is_active=subscription.is_active,
            product=published_product,
        ),
    )


async def test_update_subscription_with_nonexistent_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=product, user=user)

    nonexistent_subscription = SubscriptionWithUserIdAndProductId(
        id=uuid7(),
        is_active=False,
        user_id=user.id,
        product_id=product.id,
    )
    response = await client.put(
        f"/subscriptions/{nonexistent_subscription.id}",
        json=to_subscription_update_request_json(nonexistent_subscription),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription.id} does not exist."
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_update_subscription_with_nonexistent_user_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=product, user=user)

    subscription_with_nonexistent_user = SubscriptionWithUserIdAndProductId(
        id=subscription.id,
        is_active=False,
        user_id=uuid7(),
        product_id=product.id,
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json=to_subscription_update_request_json(subscription_with_nonexistent_user),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"User with ID {subscription_with_nonexistent_user.user_id} does not exist."
        )
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_update_subscription_with_nonexistent_product_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
    subscription_factory: SubscriptionFactory,
    user_factory: UserFactory,
) -> None:
    product = await product_factory(name="Product 1")
    user = await user_factory(email="user@example.com")
    subscription = await subscription_factory(product=product, user=user)

    subscription_with_nonexistent_product = SubscriptionWithUserIdAndProductId(
        id=subscription.id,
        is_active=False,
        user_id=user.id,
        product_id=uuid7(),
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json=to_subscription_update_request_json(subscription_with_nonexistent_product),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"Product with ID {subscription_with_nonexistent_product.product_id} "
            "does not exist."
        )
    }

    subscriptions_in_database = await select_subscriptions(session)
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )

import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from fastapi import status

from subscription_management.data_structures.domain.subscription import (
    SubscriptionWithProduct,
)
from subscription_management.data_structures.domain.user import (
    UserWithSubscriptionsWithProducts,
)
from subscription_management.testing.helpers import (
    make_product,
    make_subscription,
    make_user,
    sort_by_json_representation,
)

if TYPE_CHECKING:
    from httpx2 import AsyncClient

    from subscription_management.data_structures.domain.product import ProductStatus
    from subscription_management.testing.helpers import DatabaseHelper


async def test_create_subscription_adds_subscription_to_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscription = make_subscription(product_id=product.id, user_id=users[0].id)
    await database_helper.insert_subscriptions(subscription)

    new_subscription = make_subscription(product_id=product.id, user_id=users[1].id)
    response = await client.post(
        "/subscriptions/",
        json={
            "id": str(new_subscription.id),
            "is_active": new_subscription.is_active,
            "user_id": str(new_subscription.user_id),
            "product_id": str(new_subscription.product_id),
        },
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == {
        "id": str(new_subscription.id),
        "is_active": new_subscription.is_active,
        "product": {
            "id": str(product.id),
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": product.name,
            "status": product.status,
        },
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    expected_subscription = SubscriptionWithProduct(
        id=subscription.id, is_active=subscription.is_active, product=product
    )
    expected_new_subscription = SubscriptionWithProduct(
        id=new_subscription.id, is_active=new_subscription.is_active, product=product
    )
    assert frozenset(subscriptions_in_database) == frozenset(
        (expected_subscription, expected_new_subscription)
    )

    users_in_database = await database_helper.select_users()
    assert frozenset(users_in_database) == frozenset(
        (
            UserWithSubscriptionsWithProducts(
                id=users[0].id,
                email=users[0].email,
                subscriptions_with_products=(expected_subscription,),
            ),
            UserWithSubscriptionsWithProducts(
                id=users[1].id,
                email=users[1].email,
                subscriptions_with_products=(expected_new_subscription,),
            ),
        )
    )


@pytest.mark.parametrize("product_status", ["draft", "deprecated"])
async def test_create_subscription_for_non_published_product_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    product_status: ProductStatus,
) -> None:
    product = make_product(status=product_status)
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)

    new_subscription = make_subscription(product_id=product.id, user_id=user.id)
    response = await client.post(
        "/subscriptions/",
        json={
            "id": str(new_subscription.id),
            "is_active": new_subscription.is_active,
            "user_id": str(new_subscription.user_id),
            "product_id": str(new_subscription.product_id),
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with ID {product.id} is in {product_status} status."
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == ()


async def test_create_subscription_with_existing_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscription = make_subscription(product_id=product.id, user_id=users[0].id)
    await database_helper.insert_subscriptions(subscription)

    conflicting_subscription = make_subscription(
        id_=subscription.id, product_id=product.id, user_id=users[1].id
    )
    response = await client.post(
        "/subscriptions/",
        json={
            "id": str(conflicting_subscription.id),
            "is_active": conflicting_subscription.is_active,
            "user_id": str(conflicting_subscription.user_id),
            "product_id": str(conflicting_subscription.product_id),
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Subscription with ID {subscription.id} already exists."
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_create_subscription_with_nonexistent_user_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    await database_helper.insert_users(make_user())

    subscription_with_nonexistent_user = make_subscription(product_id=product.id)
    response = await client.post(
        "/subscriptions/",
        json={
            "id": str(subscription_with_nonexistent_user.id),
            "is_active": subscription_with_nonexistent_user.is_active,
            "user_id": str(subscription_with_nonexistent_user.user_id),
            "product_id": str(subscription_with_nonexistent_user.product_id),
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"User with ID {subscription_with_nonexistent_user.user_id} does not exist."
        )
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == ()


async def test_create_subscription_with_nonexistent_product_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    subscription_with_nonexistent_product = make_subscription(user_id=user.id)
    response = await client.post(
        "/subscriptions/",
        json={
            "id": str(subscription_with_nonexistent_product.id),
            "is_active": subscription_with_nonexistent_product.is_active,
            "user_id": str(subscription_with_nonexistent_product.user_id),
            "product_id": str(subscription_with_nonexistent_product.product_id),
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"Product with ID {subscription_with_nonexistent_product.product_id} "
            "does not exist."
        )
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == ()


async def test_delete_subscription_removes_subscription_from_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscriptions = (
        make_subscription(is_active=True, product_id=product.id, user_id=users[0].id),
        make_subscription(is_active=False, product_id=product.id, user_id=users[1].id),
    )
    await database_helper.insert_subscriptions(*subscriptions)

    response = await client.delete(f"/subscriptions/{subscriptions[0].id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscriptions[1].id,
            is_active=subscriptions[1].is_active,
            product=product,
        ),
    )


async def test_delete_subscription_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    nonexistent_subscription_id = uuid7()
    response = await client.delete(f"/subscriptions/{nonexistent_subscription_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription_id} does not exist."
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_read_subscriptions_returns_all_subscriptions(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Product 1"),
        make_product(monthly_fee_in_euros=Decimal("19.99"), name="Product 2"),
    )
    await database_helper.insert_products(*products)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscriptions = (
        make_subscription(
            is_active=True, product_id=products[0].id, user_id=users[0].id
        ),
        make_subscription(
            is_active=False, product_id=products[1].id, user_id=users[1].id
        ),
    )
    await database_helper.insert_subscriptions(*subscriptions)

    response = await client.get("/subscriptions/")

    assert response.status_code == status.HTTP_200_OK
    assert sort_by_json_representation(response.json()) == sort_by_json_representation(
        (
            {
                "id": str(subscriptions[0].id),
                "is_active": subscriptions[0].is_active,
                "product": {
                    "id": str(products[0].id),
                    "monthly_fee_in_euros": str(products[0].monthly_fee_in_euros),
                    "name": products[0].name,
                    "status": products[0].status,
                },
            },
            {
                "id": str(subscriptions[1].id),
                "is_active": subscriptions[1].is_active,
                "product": {
                    "id": str(products[1].id),
                    "monthly_fee_in_euros": str(products[1].monthly_fee_in_euros),
                    "name": products[1].name,
                    "status": products[1].status,
                },
            },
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
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    response = await client.get(f"/subscriptions/{subscription.id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(subscription.id),
        "is_active": subscription.is_active,
        "product": {
            "id": str(product.id),
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": product.name,
            "status": product.status,
        },
    }


async def test_read_subscription_by_id_returns_404_when_subscription_does_not_exist(
    client: AsyncClient,
) -> None:
    nonexistent_subscription_id = uuid7()
    response = await client.get(f"/subscriptions/{nonexistent_subscription_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription_id} does not exist."
    }


async def test_update_subscription_partially_modifies_subscription_in_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Product 1"),
        make_product(monthly_fee_in_euros=Decimal("19.99"), name="Product 2"),
    )
    await database_helper.insert_products(*products)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscription = make_subscription(
        is_active=True, product_id=products[0].id, user_id=users[0].id
    )
    await database_helper.insert_subscriptions(subscription)

    response = await client.put(
        f"/subscriptions/{subscription.id}", json={"is_active": False}
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(subscription.id),
        "is_active": False,
        "product": {
            "id": str(products[0].id),
            "monthly_fee_in_euros": str(products[0].monthly_fee_in_euros),
            "name": products[0].name,
            "status": products[0].status,
        },
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id,
            is_active=False,
            product=products[0],
        ),
    )


async def test_update_subscription_updates_subscription_in_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Product 1"),
        make_product(name="Product 2"),
    )
    await database_helper.insert_products(*products)
    users = (
        make_user(email="user1@example.com"),
        make_user(email="user2@example.com"),
    )
    await database_helper.insert_users(*users)
    subscription = make_subscription(
        is_active=True, product_id=products[0].id, user_id=users[0].id
    )
    await database_helper.insert_subscriptions(subscription)

    updated_subscription = make_subscription(
        id_=subscription.id,
        is_active=False,
        product_id=products[1].id,
        user_id=users[1].id,
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json={
            "is_active": updated_subscription.is_active,
            "user_id": str(updated_subscription.user_id),
            "product_id": str(updated_subscription.product_id),
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(updated_subscription.id),
        "is_active": updated_subscription.is_active,
        "product": {
            "id": str(products[1].id),
            "monthly_fee_in_euros": str(products[1].monthly_fee_in_euros),
            "name": products[1].name,
            "status": products[1].status,
        },
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    expected_subscription = SubscriptionWithProduct(
        id=updated_subscription.id,
        is_active=updated_subscription.is_active,
        product=products[1],
    )
    assert subscriptions_in_database == (expected_subscription,)

    users_in_database = await database_helper.select_users()
    assert frozenset(users_in_database) == frozenset(
        (
            UserWithSubscriptionsWithProducts(
                id=users[0].id,
                email=users[0].email,
                subscriptions_with_products=(),
            ),
            UserWithSubscriptionsWithProducts(
                id=users[1].id,
                email=users[1].email,
                subscriptions_with_products=(expected_subscription,),
            ),
        )
    )


@pytest.mark.parametrize("product_status", ["draft", "deprecated"])
async def test_update_subscription_to_non_published_product_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    product_status: ProductStatus,
) -> None:
    published_product = make_product(name="Published Product", status="published")
    non_published_product = make_product(
        name="Non-Published Product", status=product_status
    )
    await database_helper.insert_products(published_product, non_published_product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=published_product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json={
            "is_active": False,
            "user_id": str(user.id),
            "product_id": str(non_published_product.id),
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {non_published_product.id} is in {product_status} status."
        )
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id,
            is_active=subscription.is_active,
            product=published_product,
        ),
    )


async def test_update_subscription_with_current_non_published_product_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    deprecated_product = dataclasses.replace(product, status="deprecated")
    response = await client.put(
        f"/products/{product.id}",
        json={
            "monthly_fee_in_euros": str(deprecated_product.monthly_fee_in_euros),
            "name": deprecated_product.name,
            "status": deprecated_product.status,
        },
    )
    assert response.status_code == status.HTTP_200_OK

    response = await client.put(f"/subscriptions/{subscription.id}", json={})

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with ID {product.id} is in deprecated status."
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id,
            is_active=subscription.is_active,
            product=deprecated_product,
        ),
    )


async def test_update_subscription_with_empty_body_succeeds(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(name="Product 1")
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    response = await client.put(f"/subscriptions/{subscription.id}", json={})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(subscription.id),
        "is_active": subscription.is_active,
        "product": {
            "id": str(product.id),
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": product.name,
            "status": product.status,
        },
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id,
            is_active=subscription.is_active,
            product=product,
        ),
    )


async def test_update_subscription_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    nonexistent_subscription = make_subscription(product_id=product.id, user_id=user.id)
    response = await client.put(
        f"/subscriptions/{nonexistent_subscription.id}",
        json={
            "is_active": nonexistent_subscription.is_active,
            "user_id": str(nonexistent_subscription.user_id),
            "product_id": str(nonexistent_subscription.product_id),
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Subscription with ID {nonexistent_subscription.id} does not exist."
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_update_subscription_with_nonexistent_user_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    subscription_with_nonexistent_user = make_subscription(
        id_=subscription.id, product_id=product.id
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json={
            "is_active": subscription_with_nonexistent_user.is_active,
            "user_id": str(subscription_with_nonexistent_user.user_id),
            "product_id": str(subscription_with_nonexistent_user.product_id),
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"User with ID {subscription_with_nonexistent_user.user_id} does not exist."
        )
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )


async def test_update_subscription_with_nonexistent_product_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    subscription_with_nonexistent_product = make_subscription(
        id_=subscription.id, user_id=user.id
    )
    response = await client.put(
        f"/subscriptions/{subscription.id}",
        json={
            "is_active": subscription_with_nonexistent_product.is_active,
            "user_id": str(subscription_with_nonexistent_product.user_id),
            "product_id": str(subscription_with_nonexistent_product.product_id),
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": (
            f"Product with ID {subscription_with_nonexistent_product.product_id} "
            "does not exist."
        )
    }

    subscriptions_in_database = await database_helper.select_subscriptions()
    assert subscriptions_in_database == (
        SubscriptionWithProduct(
            id=subscription.id, is_active=subscription.is_active, product=product
        ),
    )

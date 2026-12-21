from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import uuid7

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

    from subscription_management.testing.helpers import DatabaseHelper


async def test_create_user_adds_additional_user_to_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    users = (
        make_user(email="spam@foo.org"),
        make_user(email="ham@bar.com"),
    )
    await database_helper.insert_users(*users)

    additional_user = make_user(email="test@baz.com")
    additional_user_json = {
        "id": str(additional_user.id),
        "email": additional_user.email,
    }
    response = await client.post("/users/", json=additional_user_json)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == additional_user_json | {"subscriptions": []}

    users_in_database = await database_helper.select_users()
    assert frozenset(users_in_database) == frozenset(
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        )
        for user in (*users, additional_user)
    )


async def test_create_user_with_existing_email_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    conflicting_user = make_user(email=user.email)
    response = await client.post(
        "/users/",
        json={"id": str(conflicting_user.id), "email": conflicting_user.email},
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"User with email {user.email} already exists."
    }

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        ),
    )


async def test_create_user_with_existing_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    conflicting_user = make_user(id_=user.id, email="ham@bar.com")
    response = await client.post(
        "/users/",
        json={"id": str(conflicting_user.id), "email": conflicting_user.email},
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {"detail": f"User with ID {user.id} already exists."}

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        ),
    )


async def test_delete_user_removes_user_from_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    users = (
        make_user(email="spam@foo.org"),
        make_user(email="ham@bar.com"),
    )
    await database_helper.insert_users(*users)

    response = await client.delete(f"/users/{users[0].id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=users[1].id,
            email=users[1].email,
            subscriptions_with_products=(),
        ),
    )


async def test_delete_user_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    nonexistent_user_id = uuid7()
    response = await client.delete(f"/users/{nonexistent_user_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"User with ID {nonexistent_user_id} does not exist."
    }

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        ),
    )


async def test_delete_user_also_removes_subscriptions_but_keeps_products(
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
        make_subscription(product_id=products[0].id, user_id=users[0].id),
        make_subscription(product_id=products[1].id, user_id=users[1].id),
    )
    await database_helper.insert_subscriptions(*subscriptions)

    response = await client.delete(f"/users/{users[0].id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    products_in_database = await database_helper.select_products()
    assert frozenset(products_in_database) == frozenset(products)
    subscriptions_in_database = await database_helper.select_subscriptions()
    expected_subscription_with_product = SubscriptionWithProduct(
        id=subscriptions[1].id,
        is_active=subscriptions[1].is_active,
        product=products[1],
    )
    assert subscriptions_in_database == (expected_subscription_with_product,)
    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=users[1].id,
            email=users[1].email,
            subscriptions_with_products=(expected_subscription_with_product,),
        ),
    )


async def test_read_user_by_email_returns_user(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    response = await client.get(f"/users/by-email/{user.email}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "subscriptions": [
            {
                "id": str(subscription.id),
                "is_active": subscription.is_active,
                "product": {
                    "id": str(product.id),
                    "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
                    "name": product.name,
                    "status": product.status,
                },
            }
        ],
    }


async def test_read_user_by_email_with_nonexistent_email_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    await database_helper.insert_users(make_user())

    nonexistent_email = "nonexistent@example.com"
    response = await client.get(f"/users/by-email/{nonexistent_email}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"User with email {nonexistent_email} does not exist."
    }


async def test_read_user_by_id_returns_user(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)
    user = make_user()
    await database_helper.insert_users(user)
    subscription = make_subscription(product_id=product.id, user_id=user.id)
    await database_helper.insert_subscriptions(subscription)

    response = await client.get(f"/users/{user.id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "subscriptions": [
            {
                "id": str(subscription.id),
                "is_active": subscription.is_active,
                "product": {
                    "id": str(product.id),
                    "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
                    "name": product.name,
                    "status": product.status,
                },
            }
        ],
    }


async def test_read_user_by_id_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    await database_helper.insert_users(make_user())

    nonexistent_user_id = uuid7()
    response = await client.get(f"/users/{nonexistent_user_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"User with ID {nonexistent_user_id} does not exist."
    }


async def test_read_users_returns_all_users(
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

    response = await client.get("/users/")

    assert response.status_code == status.HTTP_200_OK
    assert sort_by_json_representation(response.json()) == sort_by_json_representation(
        (
            {
                "id": str(users[0].id),
                "email": users[0].email,
                "subscriptions": [
                    {
                        "id": str(subscription.id),
                        "is_active": subscription.is_active,
                        "product": {
                            "id": str(product.id),
                            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
                            "name": product.name,
                            "status": product.status,
                        },
                    }
                ],
            },
            {
                "id": str(users[1].id),
                "email": users[1].email,
                "subscriptions": [],
            },
        )
    )


async def test_read_users_returns_empty_list_when_no_users(
    client: AsyncClient,
) -> None:
    response = await client.get("/users/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


async def test_update_user_modifies_user_in_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    users = (
        make_user(email="original@example.com"),
        make_user(email="other@example.com"),
    )
    await database_helper.insert_users(*users)

    new_email = "updated@example.com"
    response = await client.put(f"/users/{users[0].id}", json={"email": new_email})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(users[0].id),
        "email": new_email,
        "subscriptions": [],
    }

    users_in_database = await database_helper.select_users()
    assert frozenset(users_in_database) == frozenset(
        (
            UserWithSubscriptionsWithProducts(
                id=users[0].id,
                email=new_email,
                subscriptions_with_products=(),
            ),
            UserWithSubscriptionsWithProducts(
                id=users[1].id,
                email=users[1].email,
                subscriptions_with_products=(),
            ),
        )
    )


async def test_update_user_with_empty_body_succeeds(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    response = await client.put(f"/users/{user.id}", json={})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "subscriptions": [],
    }

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        ),
    )


async def test_update_user_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    user = make_user()
    await database_helper.insert_users(user)

    nonexistent_user_id = uuid7()
    response = await client.put(
        f"/users/{nonexistent_user_id}", json={"email": "updated@example.com"}
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"User with ID {nonexistent_user_id} does not exist."
    }

    users_in_database = await database_helper.select_users()
    assert users_in_database == (
        UserWithSubscriptionsWithProducts(
            id=user.id,
            email=user.email,
            subscriptions_with_products=(),
        ),
    )


async def test_update_user_with_existing_email_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    users = (
        make_user(email="original@example.com"),
        make_user(email="existing@example.com"),
    )
    await database_helper.insert_users(*users)

    response = await client.put(f"/users/{users[0].id}", json={"email": users[1].email})

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"User with email {users[1].email} already exists."
    }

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
                subscriptions_with_products=(),
            ),
        )
    )

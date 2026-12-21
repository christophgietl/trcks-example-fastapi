import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from fastapi import status

from subscription_management.testing.helpers import (
    make_product,
    sort_by_json_representation,
)

if TYPE_CHECKING:
    from httpx2 import AsyncClient

    from subscription_management.data_structures.domain.product import ProductStatus
    from subscription_management.testing.helpers import DatabaseHelper


async def test_create_product_adds_additional_product_to_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Product 1"),
        make_product(name="Product 2"),
    )
    await database_helper.insert_products(*products)

    additional_product = make_product(name="Product 3")
    additional_product_json = {
        "id": str(additional_product.id),
        "monthly_fee_in_euros": str(additional_product.monthly_fee_in_euros),
        "name": additional_product.name,
        "status": additional_product.status,
    }
    response = await client.post("/products/", json=additional_product_json)

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == additional_product_json

    products_in_database = await database_helper.select_products()
    assert frozenset(products_in_database) == frozenset((*products, additional_product))


async def test_create_product_with_existing_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(name="Some Product")
    await database_helper.insert_products(product)

    conflicting_product = make_product(id_=product.id, name="Different Product")
    response = await client.post(
        "/products/",
        json={
            "id": str(conflicting_product.id),
            "monthly_fee_in_euros": str(conflicting_product.monthly_fee_in_euros),
            "name": conflicting_product.name,
            "status": conflicting_product.status,
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with ID {product.id} already exists."
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_create_product_with_existing_name_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)

    conflicting_product = make_product(name=product.name)
    response = await client.post(
        "/products/",
        json={
            "id": str(conflicting_product.id),
            "monthly_fee_in_euros": str(conflicting_product.monthly_fee_in_euros),
            "name": conflicting_product.name,
            "status": conflicting_product.status,
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with name {product.name} already exists."
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_delete_product_removes_draft_product_from_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    draft_product = make_product(name="Product 1", status="draft")
    published_product = make_product(name="Product 2", status="published")
    await database_helper.insert_products(draft_product, published_product)

    response = await client.delete(f"/products/{draft_product.id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    products_in_database = await database_helper.select_products()
    assert products_in_database == (published_product,)


async def test_delete_product_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)

    nonexistent_product_id = uuid7()
    response = await client.delete(f"/products/{nonexistent_product_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with ID {nonexistent_product_id} does not exist."
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


@pytest.mark.parametrize("product_status", ["published", "deprecated"])
async def test_delete_product_with_non_draft_status_fails(
    client: AsyncClient,
    product_status: ProductStatus,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(status=product_status)
    await database_helper.insert_products(product)

    response = await client.delete(f"/products/{product.id}")

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot be deleted "
            f"because its status is {product.status}."
        )
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_read_product_by_id_returns_product(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)

    response = await client.get(f"/products/{product.id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(product.id),
        "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
        "name": product.name,
        "status": product.status,
    }


async def test_read_product_by_id_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    await database_helper.insert_products(make_product())

    nonexistent_product_id = uuid7()
    response = await client.get(f"/products/{nonexistent_product_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with ID {nonexistent_product_id} does not exist."
    }


async def test_read_product_by_name_returns_product(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)

    response = await client.get(f"/products/by-name/{product.name}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(product.id),
        "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
        "name": product.name,
        "status": product.status,
    }


async def test_read_product_by_name_with_nonexistent_name_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    await database_helper.insert_products(make_product())

    nonexistent_product_name = "Nonexistent Product"
    response = await client.get(f"/products/by-name/{nonexistent_product_name}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with name {nonexistent_product_name} does not exist."
    }


async def test_read_products_returns_all_products(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(monthly_fee_in_euros=Decimal("4.99"), name="Product 1"),
        make_product(monthly_fee_in_euros=Decimal("2.99"), name="Product 2"),
    )
    await database_helper.insert_products(*products)

    response = await client.get("/products/")

    assert response.status_code == status.HTTP_200_OK
    assert sort_by_json_representation(response.json()) == sort_by_json_representation(
        {
            "id": str(product.id),
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": product.name,
            "status": product.status,
        }
        for product in products
    )


async def test_read_products_returns_empty_list_when_no_products(
    client: AsyncClient,
) -> None:
    response = await client.get("/products/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


@pytest.mark.parametrize("product_status", ["published", "deprecated"])
async def test_update_product_cannot_change_non_status_attributes_of_published_product(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    product_status: ProductStatus,
) -> None:
    product = make_product(status=product_status)
    await database_helper.insert_products(product)

    response = await client.put(
        f"/products/{product.id}",
        json={
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": "Updated Product",
            "status": product.status,
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot have non-status attributes "
            f"modified because its status is {product_status}."
        )
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_update_product_modifies_product_in_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Original Product", status="draft"),
        make_product(name="Other Product", status="draft"),
    )
    await database_helper.insert_products(*products)

    updated_product = dataclasses.replace(
        products[0],
        monthly_fee_in_euros=Decimal("12.34"),
        name="Updated Product",
        status="published",
    )
    updated_product_json_without_id = {
        "monthly_fee_in_euros": str(updated_product.monthly_fee_in_euros),
        "name": updated_product.name,
        "status": updated_product.status,
    }
    response = await client.put(
        f"/products/{updated_product.id}",
        json=updated_product_json_without_id,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == updated_product_json_without_id | {
        "id": str(updated_product.id)
    }

    products_in_database = await database_helper.select_products()
    assert frozenset(products_in_database) == frozenset((updated_product, products[1]))


async def test_update_product_partially_modifies_product_in_database(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(
        monthly_fee_in_euros=Decimal("4.50"),
        name="Original Product",
        status="draft",
    )
    await database_helper.insert_products(product)

    response = await client.put(
        f"/products/{product.id}",
        json={"name": "Updated Product"},
    )

    updated_product = dataclasses.replace(product, name="Updated Product")
    updated_product_json_without_id = {
        "monthly_fee_in_euros": str(updated_product.monthly_fee_in_euros),
        "name": updated_product.name,
        "status": updated_product.status,
    }
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == updated_product_json_without_id | {"id": str(product.id)}

    products_in_database = await database_helper.select_products()
    assert products_in_database == (updated_product,)


async def test_update_product_partially_updates_status_of_published_product(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(monthly_fee_in_euros=Decimal("4.50"), status="published")
    await database_helper.insert_products(product)

    response = await client.put(
        f"/products/{product.id}",
        json={"status": "deprecated"},
    )

    updated_product = dataclasses.replace(product, status="deprecated")
    updated_product_json_without_id = {
        "monthly_fee_in_euros": str(updated_product.monthly_fee_in_euros),
        "name": updated_product.name,
        "status": updated_product.status,
    }
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == updated_product_json_without_id | {"id": str(product.id)}

    products_in_database = await database_helper.select_products()
    assert products_in_database == (updated_product,)


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [("draft", "published"), ("draft", "deprecated"), ("published", "deprecated")],
)
async def test_update_product_status_allowed_transitions_succeed(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    initial_status: ProductStatus,
    target_status: ProductStatus,
) -> None:
    product = make_product(status=initial_status)
    await database_helper.insert_products(product)

    updated_product = dataclasses.replace(product, status=target_status)
    product_json_without_id = {
        "monthly_fee_in_euros": str(updated_product.monthly_fee_in_euros),
        "name": updated_product.name,
        "status": updated_product.status,
    }
    response = await client.put(f"/products/{product.id}", json=product_json_without_id)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == product_json_without_id | {"id": str(product.id)}

    products_in_database = await database_helper.select_products()
    assert products_in_database == (updated_product,)


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [("published", "draft"), ("deprecated", "draft"), ("deprecated", "published")],
)
async def test_update_product_status_forbidden_transitions_fail(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    initial_status: ProductStatus,
    target_status: ProductStatus,
) -> None:
    product = make_product(status=initial_status)
    await database_helper.insert_products(product)

    response = await client.put(
        f"/products/{product.id}",
        json={
            "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
            "name": product.name,
            "status": target_status,
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot change status from "
            f"{initial_status} to {target_status}."
        )
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_update_product_with_empty_body_succeeds(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product(monthly_fee_in_euros=Decimal("7.77"))
    await database_helper.insert_products(product)

    response = await client.put(f"/products/{product.id}", json={})

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "id": str(product.id),
        "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
        "name": product.name,
        "status": product.status,
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


async def test_update_product_with_existing_name_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    products = (
        make_product(name="Original Product", status="draft"),
        make_product(name="Existing Product", status="draft"),
    )
    await database_helper.insert_products(*products)

    response = await client.put(
        f"/products/{products[0].id}",
        json={
            "monthly_fee_in_euros": str(products[0].monthly_fee_in_euros),
            "name": products[1].name,
            "status": products[0].status,
        },
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with name {products[1].name} already exists."
    }

    products_in_database = await database_helper.select_products()
    assert frozenset(products_in_database) == frozenset(products)


async def test_update_product_with_nonexistent_id_fails(
    client: AsyncClient,
    database_helper: DatabaseHelper,
) -> None:
    product = make_product()
    await database_helper.insert_products(product)

    nonexistent_product_id = uuid7()
    response = await client.put(
        f"/products/{nonexistent_product_id}",
        json={
            "monthly_fee_in_euros": "9.99",
            "name": "Updated Product",
            "status": "published",
        },
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with ID {nonexistent_product_id} does not exist."
    }

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)


@pytest.mark.parametrize("product_status", ["draft", "published", "deprecated"])
async def test_update_product_without_changes_succeeds(
    client: AsyncClient,
    database_helper: DatabaseHelper,
    product_status: ProductStatus,
) -> None:
    product = make_product(status=product_status)
    await database_helper.insert_products(product)

    product_json_without_id = {
        "monthly_fee_in_euros": str(product.monthly_fee_in_euros),
        "name": product.name,
        "status": product.status,
    }
    response = await client.put(f"/products/{product.id}", json=product_json_without_id)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == product_json_without_id | {"id": str(product.id)}

    products_in_database = await database_helper.select_products()
    assert products_in_database == (product,)

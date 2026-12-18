import dataclasses
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from fastapi import status

from subscription_management.data_structures.domain.product import (
    Product,
    ProductStatus,
)
from subscription_management.testing.helpers import (
    select_products,
    sorted_by_id,
    to_product_creation_request_json,
    to_product_response_json,
    to_product_update_request_json,
)

if TYPE_CHECKING:
    from httpx2 import AsyncClient
    from sqlalchemy.ext.asyncio import AsyncSession

    from subscription_management.testing.helpers import ProductFactory


async def test_create_product_adds_additional_product_to_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    products = (
        await product_factory(name="Product 1"),
        await product_factory(name="Product 2"),
    )

    additional_product = Product(
        id=uuid7(),
        monthly_fee_in_euros=Decimal("9.99"),
        name="Product 3",
        status="published",
    )
    response = await client.post(
        "/products/", json=to_product_creation_request_json(additional_product)
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json() == to_product_response_json(additional_product)

    products_in_database = await select_products(session)
    assert frozenset(products_in_database) == frozenset((*products, additional_product))


async def test_create_product_with_existing_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product")

    conflicting_product = Product(
        id=product.id,
        monthly_fee_in_euros=Decimal("8.49"),
        name="Different Product",
        status="published",
    )
    response = await client.post(
        "/products/", json=to_product_creation_request_json(conflicting_product)
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with ID {product.id} already exists."
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


async def test_create_product_with_existing_name_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product")

    conflicting_product = Product(
        id=uuid7(),
        monthly_fee_in_euros=Decimal("8.49"),
        name=product.name,
        status="published",
    )
    response = await client.post(
        "/products/", json=to_product_creation_request_json(conflicting_product)
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with name {product.name} already exists."
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


async def test_delete_product_removes_draft_product_from_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    draft_product = await product_factory(name="Product 1", status="draft")
    published_product = await product_factory(name="Product 2")

    response = await client.delete(f"/products/{draft_product.id}")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert response.content == b""

    products_in_database = await select_products(session)
    assert products_in_database == (published_product,)


async def test_delete_product_with_nonexistent_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product")

    nonexistent_product_id = uuid7()
    response = await client.delete(f"/products/{nonexistent_product_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with ID {nonexistent_product_id} does not exist."
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


@pytest.mark.parametrize("product_status", ["published", "deprecated"])
async def test_delete_product_with_non_draft_status_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    product_status: ProductStatus,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product", status=product_status)

    response = await client.delete(f"/products/{product.id}")

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot be deleted "
            f"because its status is {product.status}."
        )
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


async def test_read_product_by_id_returns_product(
    client: AsyncClient,
    product_factory: ProductFactory,
) -> None:
    product = await product_factory(name="Test Product")

    response = await client.get(f"/products/{product.id}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_product_response_json(product)


async def test_read_product_by_id_with_nonexistent_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
) -> None:
    _ = await product_factory(name="Test Product")

    nonexistent_product_id = uuid7()
    response = await client.get(f"/products/{nonexistent_product_id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with ID {nonexistent_product_id} does not exist."
    }


async def test_read_product_by_name_returns_product(
    client: AsyncClient,
    product_factory: ProductFactory,
) -> None:
    product = await product_factory(name="Test Product")

    response = await client.get(f"/products/by-name/{product.name}")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_product_response_json(product)


async def test_read_product_by_name_with_nonexistent_name_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
) -> None:
    _ = await product_factory(name="Test Product")

    nonexistent_product_name = "Nonexistent Product"
    response = await client.get(f"/products/by-name/{nonexistent_product_name}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {
        "detail": f"Product with name {nonexistent_product_name} does not exist."
    }


async def test_read_products_returns_all_products(
    client: AsyncClient,
    product_factory: ProductFactory,
) -> None:
    products = (
        await product_factory(name="Product 1"),
        await product_factory(name="Product 2"),
    )

    response = await client.get("/products/")

    assert response.status_code == status.HTTP_200_OK
    assert sorted_by_id(response.json()) == sorted_by_id(
        to_product_response_json(product) for product in products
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
    product_factory: ProductFactory,
    product_status: ProductStatus,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product", status=product_status)

    response = await client.put(
        f"/products/{product.id}",
        json=to_product_update_request_json(
            dataclasses.replace(product, name="Updated Product")
        ),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot have non-status attributes "
            f"modified because its status is {product_status}."
        )
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


async def test_update_product_modifies_product_in_database(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    products = (
        await product_factory(name="Original Product", status="draft"),
        await product_factory(name="Other Product", status="draft"),
    )

    updated_product = dataclasses.replace(
        products[0], name="Updated Product", status="published"
    )
    response = await client.put(
        f"/products/{updated_product.id}",
        json=to_product_update_request_json(updated_product),
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_product_response_json(updated_product)

    products_in_database = await select_products(session)
    assert frozenset(products_in_database) == frozenset((updated_product, products[1]))


@pytest.mark.parametrize(
    ("initial_status", "target_status"),
    [("published", "draft"), ("deprecated", "draft"), ("deprecated", "published")],
)
async def test_update_product_status_forbidden_transitions_fail(
    client: AsyncClient,
    product_factory: ProductFactory,
    initial_status: ProductStatus,
    session: AsyncSession,
    target_status: ProductStatus,
) -> None:
    product = await product_factory(name="Test Product", status=initial_status)

    response = await client.put(
        f"/products/{product.id}",
        json=to_product_update_request_json(
            dataclasses.replace(product, status=target_status)
        ),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": (
            f"Product with ID {product.id} cannot change status from "
            f"{initial_status} to {target_status}."
        )
    }

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


async def test_update_product_with_existing_name_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    products = (
        await product_factory(name="Original Product", status="draft"),
        await product_factory(name="Existing Product", status="draft"),
    )

    response = await client.put(
        f"/products/{products[0].id}",
        json=to_product_update_request_json(
            dataclasses.replace(products[0], name=products[1].name)
        ),
    )

    assert response.status_code == status.HTTP_409_CONFLICT
    assert response.json() == {
        "detail": f"Product with name '{products[1].name}' already exists."
    }

    products_in_database = await select_products(session)
    assert frozenset(products_in_database) == frozenset(products)


async def test_update_product_with_nonexistent_id_fails(
    client: AsyncClient,
    product_factory: ProductFactory,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product")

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

    products_in_database = await select_products(session)
    assert products_in_database == (product,)


@pytest.mark.parametrize("product_status", ["draft", "published", "deprecated"])
async def test_update_product_without_changes_succeeds(
    client: AsyncClient,
    product_factory: ProductFactory,
    product_status: ProductStatus,
    session: AsyncSession,
) -> None:
    product = await product_factory(name="Test Product", status=product_status)

    response = await client.put(
        f"/products/{product.id}",
        json=to_product_update_request_json(product),
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == to_product_response_json(product)

    products_in_database = await select_products(session)
    assert products_in_database == (product,)

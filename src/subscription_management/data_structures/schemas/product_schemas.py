# pyright: reportUninitializedInstanceVariable=false
# See https://github.com/pydantic/pydantic/issues/10377#issuecomment-2342806423
from decimal import Decimal
from typing import Annotated, Final, Self, final
from uuid import UUID

from pydantic import BaseModel, Field

from subscription_management.data_structures.domain.product import (
    Product,
    ProductStatus,
)

_FEE_IN_EUROS_FIELD: Final = Field(decimal_places=2, ge=Decimal("0.00"))


class _ProductSchemaWithoutId(BaseModel, frozen=True):
    monthly_fee_in_euros: Annotated[Decimal, _FEE_IN_EUROS_FIELD]
    name: str
    status: ProductStatus


class _ProductSchemaWithId(_ProductSchemaWithoutId, frozen=True):
    id: UUID


@final
class PostProductRequest(_ProductSchemaWithId, frozen=True):
    def to_product(self) -> Product:
        return Product(
            id=self.id,
            monthly_fee_in_euros=self.monthly_fee_in_euros,
            name=self.name,
            status=self.status,
        )


@final
class ProductResponse(_ProductSchemaWithId, frozen=True):
    @classmethod
    def from_product(cls, product: Product) -> Self:
        return cls(
            id=product.id,
            monthly_fee_in_euros=product.monthly_fee_in_euros,
            name=product.name,
            status=product.status,
        )


@final
class PutProductRequest(_ProductSchemaWithoutId, frozen=True):
    def to_product(self, id_: UUID) -> Product:
        return Product(
            id=id_,
            monthly_fee_in_euros=self.monthly_fee_in_euros,
            name=self.name,
            status=self.status,
        )

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, ClassVar, Final, final

from fastapi import Depends
from sqlalchemy import delete, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from trcks.oop import AwaitableTupleWrapper, Wrapper

from subscription_management.data_structures.domain.product_error import (
    ProductWithIdDoesNotExistError,
)
from subscription_management.data_structures.domain.subscription_error import (
    SubscriptionWithIdAlreadyExistsError,
    SubscriptionWithIdDoesNotExistError,
)
from subscription_management.data_structures.domain.user_error import (
    UserWithIdDoesNotExistError,
)
from subscription_management.data_structures.models import SubscriptionModel
from subscription_management.logic.database import AsyncSessionDep  # noqa: TC001
from subscription_management.logic.repositories.product_repository import (
    ProductRepositoryDep,  # noqa: TC001
)
from subscription_management.logic.repositories.user_repository import (
    UserRepositoryDep,  # noqa: TC001
)

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm.interfaces import LoaderOption
    from trcks import AwaitableResult, AwaitableTuple, Result

    from subscription_management.data_structures.domain.subscription import (
        SubscriptionWithProduct,
        SubscriptionWithUserIdAndProductId,
    )

type _ProductOrUserDoesNotExistError = (
    ProductWithIdDoesNotExistError | UserWithIdDoesNotExistError
)

type SubscriptionRepositoryDep = Annotated[SubscriptionRepository, Depends()]


@final
@dataclass(frozen=True, slots=True)
class SubscriptionRepository:
    _PRODUCT_LOADER_OPTION: ClassVar[Final[LoaderOption]] = selectinload(
        SubscriptionModel.product
    )

    _session: AsyncSessionDep
    _product_repository: ProductRepositoryDep
    _user_repository: UserRepositoryDep

    def _ensure_that_product_and_user_exist(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> AwaitableResult[_ProductOrUserDoesNotExistError, None]:
        return (
            Wrapper(subscription)
            .tap_to_awaitable_result(
                lambda sn: self._product_repository.read_product_by_id(sn.product_id)
            )
            .tap_success_to_awaitable_result(
                lambda sn: self._user_repository.read_user_by_id(sn.user_id)
            )
            .map_success(lambda _: None)
            .core
        )

    async def _create_subscription(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> Result[SubscriptionWithIdAlreadyExistsError, SubscriptionModel]:
        statement = (
            insert(SubscriptionModel)
            .values(
                id=subscription.id,
                is_active=subscription.is_active,
                user_id=subscription.user_id,
                product_id=subscription.product_id,
            )
            .returning(SubscriptionModel)
            .options(self._PRODUCT_LOADER_OPTION)
        )
        try:
            scalars = await self._session.scalars(statement=statement)
        except IntegrityError as e:
            match e.orig:
                case sqlite3.IntegrityError(
                    sqlite_errorcode=sqlite3.SQLITE_CONSTRAINT_PRIMARYKEY,
                ):
                    return "failure", SubscriptionWithIdAlreadyExistsError(
                        id=subscription.id
                    )
                case _:  # pragma: no cover
                    raise
        else:
            return "success", scalars.one()

    async def _delete_subscription(
        self, id_: UUID
    ) -> Result[SubscriptionWithIdDoesNotExistError, SubscriptionModel]:
        statement = (
            delete(SubscriptionModel)
            .where(SubscriptionModel.id == id_)
            .returning(SubscriptionModel)
            .options(self._PRODUCT_LOADER_OPTION)
        )
        subscription_model = await self._session.scalar(statement=statement)
        if subscription_model is None:
            return "failure", SubscriptionWithIdDoesNotExistError(id=id_)
        return "success", subscription_model

    async def _read_subscription_by_id(
        self, id_: UUID
    ) -> Result[SubscriptionWithIdDoesNotExistError, SubscriptionModel]:
        subscription_model = await self._session.get(SubscriptionModel, id_)
        if subscription_model is None:
            return "failure", SubscriptionWithIdDoesNotExistError(id=id_)
        return "success", subscription_model

    async def _read_subscription_with_product_by_id(
        self, id_: UUID
    ) -> Result[SubscriptionWithIdDoesNotExistError, SubscriptionModel]:
        subscription_model = await self._session.get(
            SubscriptionModel,
            id_,
            options=(self._PRODUCT_LOADER_OPTION,),
        )
        if subscription_model is None:
            return "failure", SubscriptionWithIdDoesNotExistError(id=id_)
        return "success", subscription_model

    async def _read_subscriptions_with_products(self) -> tuple[SubscriptionModel, ...]:
        statement = (
            select(SubscriptionModel)
            .options(self._PRODUCT_LOADER_OPTION)
            .order_by(SubscriptionModel.id)
        )
        scalars = await self._session.scalars(statement=statement)
        return tuple(scalars.all())

    async def _update_subscription(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> Result[SubscriptionWithIdDoesNotExistError, SubscriptionModel]:
        statement = (
            update(SubscriptionModel)
            .where(SubscriptionModel.id == subscription.id)
            .values(
                is_active=subscription.is_active,
                user_id=subscription.user_id,
                product_id=subscription.product_id,
            )
            .returning(SubscriptionModel)
            .options(self._PRODUCT_LOADER_OPTION)
        )
        subscription_model = await self._session.scalar(statement=statement)
        if subscription_model is None:
            return "failure", SubscriptionWithIdDoesNotExistError(id=subscription.id)
        return "success", subscription_model

    def create_subscription(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> AwaitableResult[
        _ProductOrUserDoesNotExistError | SubscriptionWithIdAlreadyExistsError,
        SubscriptionWithProduct,
    ]:
        return (
            Wrapper(subscription)
            # Foreign key errors from SQLite do not contain any indication
            # about which foreign key failed.
            # Therefore, we read the related entities first
            # in order to provide more specific `Failure`s:
            .tap_to_awaitable_result(self._ensure_that_product_and_user_exist)
            .map_success_to_awaitable_result(self._create_subscription)
            .map_success(SubscriptionModel.to_subscription_with_product)
            .core
        )

    def delete_subscription(
        self, id_: UUID
    ) -> AwaitableResult[SubscriptionWithIdDoesNotExistError, SubscriptionWithProduct]:
        return (
            Wrapper(id_)
            .map_to_awaitable_result(self._delete_subscription)
            .map_success(SubscriptionModel.to_subscription_with_product)
            .core
        )

    def read_subscription_by_id(
        self, id_: UUID
    ) -> AwaitableResult[
        SubscriptionWithIdDoesNotExistError, SubscriptionWithUserIdAndProductId
    ]:
        return (
            Wrapper(id_)
            .map_to_awaitable_result(self._read_subscription_by_id)
            .map_success(SubscriptionModel.to_subscription_with_user_id_and_product_id)
            .core
        )

    def read_subscription_with_product_by_id(
        self, id_: UUID
    ) -> AwaitableResult[SubscriptionWithIdDoesNotExistError, SubscriptionWithProduct]:
        return (
            Wrapper(id_)
            .map_to_awaitable_result(self._read_subscription_with_product_by_id)
            .map_success(SubscriptionModel.to_subscription_with_product)
            .core
        )

    def read_subscriptions_with_products(
        self,
    ) -> AwaitableTuple[SubscriptionWithProduct]:
        return (
            AwaitableTupleWrapper(self._read_subscriptions_with_products())
            .map(SubscriptionModel.to_subscription_with_product)
            .core
        )

    def update_subscription(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> AwaitableResult[
        _ProductOrUserDoesNotExistError | SubscriptionWithIdDoesNotExistError,
        SubscriptionWithProduct,
    ]:
        return (
            Wrapper(subscription)
            # Foreign key errors from SQLite do not contain any indication
            # about which foreign key failed.
            # Therefore, we read the related entities first
            # in order to provide more specific `Failure`s:
            .tap_to_awaitable_result(self._ensure_that_product_and_user_exist)
            .map_success_to_awaitable_result(self._update_subscription)
            .map_success(SubscriptionModel.to_subscription_with_product)
            .core
        )

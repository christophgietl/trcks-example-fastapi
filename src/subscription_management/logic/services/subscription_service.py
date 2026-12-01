from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, assert_never, final

from fastapi import Depends
from trcks.oop import Wrapper

from subscription_management.data_structures.domain.do_not_update import (
    DO_NOT_UPDATE,
)
from subscription_management.data_structures.domain.product_error import (
    ProductNotSubscribableBecauseStatusError,
    ProductWithIdDoesNotExistError,
)
from subscription_management.data_structures.domain.subscription import (
    SubscriptionWithProduct,
    SubscriptionWithUserIdAndProductId,
)
from subscription_management.logic.repositories.product_repository import (
    ProductRepositoryDep,  # noqa: TC001
)
from subscription_management.logic.repositories.subscription_repository import (
    SubscriptionRepositoryDep,  # noqa: TC001
)

if TYPE_CHECKING:
    from uuid import UUID

    from trcks import AwaitableResult, AwaitableTuple, Result

    from subscription_management.data_structures.domain.product import Product
    from subscription_management.data_structures.domain.subscription import (
        SubscriptionUpdate,
        SubscriptionWithProductAndUser,
    )
    from subscription_management.data_structures.domain.subscription_error import (
        SubscriptionWithIdAlreadyExistsError,
        SubscriptionWithIdDoesNotExistError,
    )
    from subscription_management.data_structures.domain.user_error import (
        UserWithIdDoesNotExistError,
    )

type _ProductNotSubscribableError = (
    ProductNotSubscribableBecauseStatusError | ProductWithIdDoesNotExistError
)

type SubscriptionServiceDep = Annotated[SubscriptionService, Depends()]


@final
@dataclass(frozen=True, kw_only=True, slots=True)
class SubscriptionService:
    _product_repository: ProductRepositoryDep
    _subscription_repository: SubscriptionRepositoryDep

    @staticmethod
    def _ensure_product_status_is_published(
        product: Product, subscription: SubscriptionWithUserIdAndProductId
    ) -> Result[
        ProductNotSubscribableBecauseStatusError,
        SubscriptionWithUserIdAndProductId,
    ]:
        match product.status:
            case "draft" | "deprecated":
                return "failure", ProductNotSubscribableBecauseStatusError(
                    id=product.id, status=product.status
                )
            case "published":
                return "success", subscription
            case _:  # pragma: no cover
                assert_never(product.status)  # pyright: ignore[reportUnreachable]

    @staticmethod
    def _merge_with_update(
        before: SubscriptionWithProductAndUser, update: SubscriptionUpdate
    ) -> SubscriptionWithUserIdAndProductId:
        return SubscriptionWithUserIdAndProductId(
            id=before.id,
            is_active=(
                before.is_active
                if update.is_active is DO_NOT_UPDATE
                else update.is_active
            ),
            user_id=(
                before.user.id if update.user_id is DO_NOT_UPDATE else update.user_id
            ),
            product_id=(
                before.product.id
                if update.product_id is DO_NOT_UPDATE
                else update.product_id
            ),
        )

    def _read_product_and_ensure_status_is_published(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> AwaitableResult[
        _ProductNotSubscribableError, SubscriptionWithUserIdAndProductId
    ]:
        return (
            Wrapper(subscription.product_id)
            .map_to_awaitable_result(self._product_repository.read_product_by_id)
            .map_success_to_result(
                self._ensure_product_status_is_published,
                subscription=subscription,
            )
            .core
        )

    @staticmethod
    def _to_subscription_with_product(
        subscription: SubscriptionWithProductAndUser,
    ) -> SubscriptionWithProduct:
        return SubscriptionWithProduct(
            id=subscription.id,
            is_active=subscription.is_active,
            product=subscription.product,
        )

    def create_subscription(
        self, subscription: SubscriptionWithUserIdAndProductId
    ) -> AwaitableResult[
        _ProductNotSubscribableError
        | SubscriptionWithIdAlreadyExistsError
        | UserWithIdDoesNotExistError,
        SubscriptionWithProduct,
    ]:
        return (
            Wrapper(subscription)
            .map_to_awaitable_result(self._read_product_and_ensure_status_is_published)
            .map_success_to_awaitable_result(
                self._subscription_repository.create_subscription
            )
            .core
        )

    def delete_subscription(
        self, id_: UUID
    ) -> AwaitableResult[SubscriptionWithIdDoesNotExistError, SubscriptionWithProduct]:
        return self._subscription_repository.delete_subscription(id_)

    def read_subscription_by_id(
        self, id_: UUID
    ) -> AwaitableResult[SubscriptionWithIdDoesNotExistError, SubscriptionWithProduct]:
        return (
            Wrapper(id_)
            .map_to_awaitable_result(
                self._subscription_repository.read_subscription_by_id
            )
            .map_success(self._to_subscription_with_product)
            .core
        )

    def read_subscriptions(self) -> AwaitableTuple[SubscriptionWithProduct]:
        return self._subscription_repository.read_subscriptions()

    def update_subscription(
        self, update: SubscriptionUpdate
    ) -> AwaitableResult[
        _ProductNotSubscribableError
        | SubscriptionWithIdDoesNotExistError
        | UserWithIdDoesNotExistError,
        SubscriptionWithProduct,
    ]:
        return (
            Wrapper(update.id)
            .map_to_awaitable_result(
                self._subscription_repository.read_subscription_by_id
            )
            .map_success(self._merge_with_update, update=update)
            .map_success_to_awaitable_result(
                self._read_product_and_ensure_status_is_published
            )
            .map_success_to_awaitable_result(
                self._subscription_repository.update_subscription
            )
            .core
        )

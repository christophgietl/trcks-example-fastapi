from typing import TYPE_CHECKING, Final

from fastapi import FastAPI

from subscription_management.logic.routers.health_router import health_router
from subscription_management.logic.routers.product_router import product_router
from subscription_management.logic.routers.subscription_router import (
    subscription_router,
)
from subscription_management.logic.routers.user_router import user_router

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping


type _Dependency = Callable[..., object]

_NO_OVERRIDES: Final[frozendict[_Dependency, _Dependency]] = frozendict()


def create_app(
    *,
    dependency_overrides: Mapping[_Dependency, _Dependency] = _NO_OVERRIDES,
) -> FastAPI:
    application = FastAPI(title="subscription-management")
    application.dependency_overrides.update(dependency_overrides)
    application.include_router(health_router)
    application.include_router(product_router)
    application.include_router(subscription_router)
    application.include_router(user_router)
    return application


app = create_app()

from typing import TYPE_CHECKING

import pytest

from subscription_management.data_structures.domain.user_error import (
    UserWithIdDoesNotExistError,
)
from subscription_management.logic.repositories.user_repository import UserRepository
from subscription_management.testing.helpers import make_user

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class TestUserRepository:
    @pytest.fixture
    def repository(self, session: AsyncSession) -> UserRepository:
        return UserRepository(session)

    async def test_update_user_returns_failure_for_nonexistent_id(
        self, repository: UserRepository
    ) -> None:
        nonexistent_user = make_user()
        result = await repository.update_user(nonexistent_user)

        assert result == (
            "failure",
            UserWithIdDoesNotExistError(id=nonexistent_user.id),
        )

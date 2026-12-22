from typing import Self

from serch.auth.repository import AuthRepository
from serch.db import UnitOfWork


class AuthUnitOfWork(UnitOfWork):
    """Transaction over login codes, sessions and users."""

    auth: AuthRepository

    def __enter__(self) -> Self:
        super().__enter__()
        self.auth = AuthRepository(self.connection)

        return self

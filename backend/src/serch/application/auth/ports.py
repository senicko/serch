from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.domain.auth.models import LoginCode, User


class Mailer(Protocol):
    async def send(self, to: str, subject: str, text: str) -> None:
        """Send a plain text email."""
        ...


class AuthRepo(Protocol):
    """Login codes, sessions and users. Never commits."""

    async def lock_email(self, email: str) -> None:
        """Block other transactions that lock the same email until this one ends."""
        ...

    async def delete_login_codes_older_than(self, age: timedelta) -> None: ...

    async def count_login_codes_since(self, email: str, age: timedelta) -> int:
        """Count the codes created for an email within the last `age`."""
        ...

    async def add_login_code(self, email: str, code_hash: bytes, lifetime: timedelta) -> UUID:
        """Store a login code and return its login ID."""
        ...

    async def claim_login_attempt(self, login_id: UUID, max_attempts: int) -> LoginCode | None:
        """
        Count one login attempt and lock the code until the transaction ends.

        Returns:
            The code, or None if it is unknown, used, expired or out of attempts.
        """
        ...

    async def mark_login_code_used(self, login_id: UUID) -> None: ...

    async def get_or_create_user(self, email: str) -> User:
        """Return the user with this email, ignoring case, creating it if needed."""
        ...

    async def add_session(self, user_id: UUID, token_hash: bytes, lifetime: timedelta) -> None: ...

    async def find_session_user(self, token_hash: bytes) -> User | None:
        """Return the user who owns an unexpired session, or None."""
        ...

    async def delete_session(self, token_hash: bytes) -> None: ...

    async def delete_expired_sessions(self, user_id: UUID) -> None: ...


class AuthUnitOfWork(Protocol):
    """
    Transaction over login codes, sessions and users.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    """

    @property
    def auth_repo(self) -> AuthRepo: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...

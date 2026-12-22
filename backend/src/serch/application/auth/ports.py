from datetime import timedelta
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from serch.domain.auth.models import LoginCode, NewSession, User


class AuthService(Protocol):
    """Logs users in with single-use email codes and manages their sessions."""

    def request_login_code(self, email: str) -> UUID:
        """
        Email a short-lived login code.

        Returns:
            The login ID to pass to `log_in` with the code.

        Raises:
            TooManyLoginCodesError: The address has requested too many codes recently.
        """
        ...

    def log_in(self, login_id: UUID, code: str) -> NewSession | None:
        """
        Exchange a code for a session, creating the user on first login.

        Every call counts towards the attempt limit of the code. Concurrent calls for the same
        login ID run one at a time.

        Returns:
            The new session, or None if the code is wrong, used, expired or out of attempts.
        """
        ...

    def find_user(self, token: str) -> User | None:
        """Return the user who owns an unexpired session, or None."""
        ...

    def log_out(self, token: str) -> None:
        """Delete the session. Does nothing if it does not exist."""
        ...


class Mailer(Protocol):
    def send(self, to: str, subject: str, text: str) -> None:
        """Send a plain text email."""
        ...


class AuthRepo(Protocol):
    """Login codes, sessions and users. Never commits."""

    def lock_email(self, email: str) -> None:
        """Block other transactions that lock the same email until this one ends."""
        ...

    def delete_login_codes_older_than(self, age: timedelta) -> None: ...

    def count_login_codes_since(self, email: str, age: timedelta) -> int:
        """Count the codes created for an email within the last `age`."""
        ...

    def add_login_code(self, email: str, code_hash: bytes, lifetime: timedelta) -> UUID:
        """Store a login code and return its login ID."""
        ...

    def claim_login_attempt(self, login_id: UUID, max_attempts: int) -> LoginCode | None:
        """
        Count one login attempt and lock the code until the transaction ends.

        Returns:
            The code, or None if it is unknown, used, expired or out of attempts.
        """
        ...

    def mark_login_code_used(self, login_id: UUID) -> None: ...

    def get_or_create_user(self, email: str) -> User:
        """Return the user with this email, ignoring case, creating it if needed."""
        ...

    def add_session(self, user_id: UUID, token_hash: bytes, lifetime: timedelta) -> None: ...

    def find_session_user(self, token_hash: bytes) -> User | None:
        """Return the user who owns an unexpired session, or None."""
        ...

    def delete_session(self, token_hash: bytes) -> None: ...

    def delete_expired_sessions(self, user_id: UUID) -> None: ...


class AuthUnitOfWork(Protocol):
    """
    Transaction over login codes, sessions and users.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    """

    @property
    def auth_repo(self) -> AuthRepo: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

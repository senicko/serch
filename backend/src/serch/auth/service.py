"""Email code login and sessions."""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from serch.auth.models import NewSession, User
from serch.auth.ports import Mailer
from serch.auth.unit_of_work import AuthUnitOfWork

CODE_LIFETIME = timedelta(minutes=10)
CODE_RETENTION = timedelta(days=1)
SESSION_LIFETIME = timedelta(days=30)
MAX_ATTEMPTS_PER_CODE = 5
MAX_CODES_PER_HOUR = 5


class TooManyCodes(Exception):
    """The email address has reached `MAX_CODES_PER_HOUR`."""


@dataclass(frozen=True)
class AuthService:
    """Logs users in with single-use email codes and manages their sessions."""

    unit_of_work: Callable[[], AuthUnitOfWork]
    mailer: Mailer
    secret_key: str = field(repr=False)

    def request_code(self, email: str) -> UUID:
        """Email a login code valid for `CODE_LIFETIME`.

        Returns:
            The login ID to pass to `log_in` with the code.

        Raises:
            TooManyCodes: The address has reached `MAX_CODES_PER_HOUR`.
        """

        email = email.lower()
        code = f"{secrets.randbelow(1_000_000):06}"

        with self.unit_of_work() as uow:
            uow.auth.lock_email(email)
            uow.auth.delete_codes_older_than(CODE_RETENTION)

            if uow.auth.count_codes_since(email, timedelta(hours=1)) >= MAX_CODES_PER_HOUR:
                raise TooManyCodes

            login_id = uow.auth.add_code(email, self._hash_code(code), CODE_LIFETIME)
            uow.commit()

        minutes = CODE_LIFETIME // timedelta(minutes=1)

        self.mailer.send(
            to=email,
            subject="Your login code",
            text=f"Your login code is {code}\n\n"
            f"It works once and expires in {minutes} minutes. "
            "If you did not ask for it, ignore this email.\n",
        )

        return login_id

    def log_in(self, login_id: UUID, code: str) -> NewSession | None:
        """
        Exchange a code for a session, creating the user on first login.

        Every call counts towards `MAX_ATTEMPTS_PER_CODE`. Concurrent calls for the same login ID
        run one at a time.

        Returns:
            The new session, or None if the code is wrong, used, expired or out of attempts.
        """

        with self.unit_of_work() as uow:
            login = uow.auth.claim_attempt(login_id, MAX_ATTEMPTS_PER_CODE)
            if login is None:
                return None

            if not hmac.compare_digest(login.code_hash, self._hash_code(code)):
                uow.commit()
                return None

            uow.auth.mark_code_used(login_id)
            user = uow.auth.get_or_create_user(login.email)
            uow.auth.delete_expired_sessions(user.id)

            token = secrets.token_urlsafe(32)
            uow.auth.add_session(user.id, hash_token(token), SESSION_LIFETIME)
            uow.commit()

            return NewSession(token=token, user=user)

    def find_user(self, token: str) -> User | None:
        """Return the user who owns an unexpired session, or None."""

        with self.unit_of_work() as uow:
            return uow.auth.find_session_user(hash_token(token))

    def log_out(self, token: str) -> None:
        """Delete the session. Does nothing if it does not exist."""

        with self.unit_of_work() as uow:
            uow.auth.delete_session(hash_token(token))
            uow.commit()

    def _hash_code(self, code: str) -> bytes:
        """Return the HMAC-SHA256 of a login code, keyed with `secret_key`."""

        return hmac.digest(self.secret_key.encode(), code.encode(), "sha256")


def hash_token(token: str) -> bytes:
    """Return the SHA-256 of a session token."""

    return hashlib.sha256(token.encode()).digest()

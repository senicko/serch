"""Email code login and sessions."""

import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from serch.application.auth.ports import AuthUnitOfWork, Mailer
from serch.domain.auth.errors import TooManyCodes
from serch.domain.auth.models import NewSession, User

CODE_LIFETIME = timedelta(minutes=10)
CODE_RETENTION = timedelta(days=1)
SESSION_LIFETIME = timedelta(days=30)
MAX_ATTEMPTS_PER_CODE = 5
MAX_CODES_PER_HOUR = 5


@dataclass(frozen=True)
class EmailCodeAuthService:
    unit_of_work: Callable[[], AuthUnitOfWork]
    mailer: Mailer
    secret_key: str = field(repr=False)

    def request_code(self, email: str) -> UUID:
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

            return NewSession(token=token, user=user, lifetime=SESSION_LIFETIME)

    def find_user(self, token: str) -> User | None:
        with self.unit_of_work() as uow:
            return uow.auth.find_session_user(hash_token(token))

    def log_out(self, token: str) -> None:
        with self.unit_of_work() as uow:
            uow.auth.delete_session(hash_token(token))
            uow.commit()

    def _hash_code(self, code: str) -> bytes:
        """Return the HMAC-SHA256 of a login code, keyed with `secret_key`."""

        return hmac.digest(self.secret_key.encode(), code.encode(), "sha256")


def hash_token(token: str) -> bytes:
    """Return the SHA-256 of a session token."""

    return hashlib.sha256(token.encode()).digest()

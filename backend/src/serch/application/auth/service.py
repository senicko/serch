import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from serch.application.auth.ports import AuthUnitOfWork, Mailer
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import NewSession, User

LOGIN_CODE_LIFETIME = timedelta(minutes=10)
LOGIN_CODE_RETENTION = timedelta(days=1)
SESSION_LIFETIME = timedelta(days=30)
MAX_ATTEMPTS_PER_LOGIN_CODE = 5
MAX_LOGIN_CODES_PER_HOUR = 5


@dataclass(frozen=True)
class AuthService:
    """Logs users in with single-use email codes and manages their sessions."""

    unit_of_work: Callable[[], AuthUnitOfWork]
    mailer: Mailer
    secret_key: str = field(repr=False)

    async def request_login_code(self, email: str) -> UUID:
        """
        Email a short-lived login code.

        Returns:
            The login ID to pass to `log_in` with the code.

        Raises:
            TooManyLoginCodesError: The address has requested too many codes recently.
        """

        email = email.lower()
        code = f"{secrets.randbelow(1_000_000):06}"

        async with self.unit_of_work() as uow:
            await uow.auth_repo.lock_email(email)
            await uow.auth_repo.delete_login_codes_older_than(LOGIN_CODE_RETENTION)

            recent_login_codes = await uow.auth_repo.count_login_codes_since(
                email, timedelta(hours=1)
            )
            if recent_login_codes >= MAX_LOGIN_CODES_PER_HOUR:
                raise TooManyLoginCodesError

            login_id = await uow.auth_repo.add_login_code(
                email, self._hash_login_code(code), LOGIN_CODE_LIFETIME
            )

            await uow.commit()

        minutes = LOGIN_CODE_LIFETIME // timedelta(minutes=1)

        await self.mailer.send(
            to=email,
            subject="Your code",
            text=f"Your code is {code}\n\n"
            f"It works once and expires in {minutes} minutes. "
            "If you did not ask for it, ignore this email.\n",
        )

        return login_id

    async def log_in(self, login_id: UUID, code: str) -> NewSession | None:
        """
        Exchange a code for a session, creating the user on first login.

        Every call counts towards the attempt limit of the code. Concurrent calls for the same
        login ID run one at a time.

        Returns:
            The new session, or None if the code is wrong, used, expired or out of attempts.
        """

        async with self.unit_of_work() as uow:
            login = await uow.auth_repo.claim_login_attempt(login_id, MAX_ATTEMPTS_PER_LOGIN_CODE)
            if login is None:
                return None

            if not hmac.compare_digest(login.code_hash, self._hash_login_code(code)):
                await uow.commit()
                return None

            await uow.auth_repo.mark_login_code_used(login_id)
            user = await uow.auth_repo.get_or_create_user(login.email)
            await uow.auth_repo.delete_expired_sessions(user.id)

            token = secrets.token_urlsafe(32)
            await uow.auth_repo.add_session(user.id, hash_session_token(token), SESSION_LIFETIME)
            await uow.commit()

            return NewSession(token=token, user=user, lifetime=SESSION_LIFETIME)

    async def find_user(self, token: str) -> User | None:
        """Return the user who owns an unexpired session, or None."""

        async with self.unit_of_work() as uow:
            return await uow.auth_repo.find_session_user(hash_session_token(token))

    async def log_out(self, token: str) -> None:
        """Delete the session. Does nothing if it does not exist."""

        async with self.unit_of_work() as uow:
            await uow.auth_repo.delete_session(hash_session_token(token))
            await uow.commit()

    def _hash_login_code(self, code: str) -> bytes:
        """Return the HMAC-SHA256 of a login code, keyed with `secret_key`."""

        return hmac.digest(self.secret_key.encode(), code.encode(), "sha256")


def hash_session_token(token: str) -> bytes:
    """Return the SHA-256 of a session token."""

    return hashlib.sha256(token.encode()).digest()

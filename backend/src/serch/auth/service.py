"""Email code login and sessions."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID

from psycopg.rows import class_row
from psycopg_pool import ConnectionPool

from serch.auth.ports import Mailer

CODE_LIFETIME = timedelta(minutes=10)
SESSION_LIFETIME = timedelta(days=30)
MAX_ATTEMPTS_PER_CODE = 5
MAX_CODES_PER_HOUR = 5


class TooManyCodes(Exception):
    """The email address has reached `MAX_CODES_PER_HOUR`."""


@dataclass(frozen=True)
class User:
    id: UUID
    email: str


@dataclass(frozen=True)
class NewSession:
    """A created session. `token` is not stored and cannot be retrieved again."""

    token: str = field(repr=False)
    user: User


@dataclass(frozen=True)
class AuthService:
    """Logs users in with single-use email codes and manages their sessions."""

    pool: ConnectionPool
    mailer: Mailer
    secret_key: str = field(repr=False)

    def request_code(self, email: str) -> UUID:
        """
        Email a login code valid for `CODE_LIFETIME`.

        Returns:
            The login ID to pass to `log_in` with the code.

        Raises:
            TooManyCodes: The address has reached `MAX_CODES_PER_HOUR`.
        """
        email = email.lower()
        code = f"{secrets.randbelow(1_000_000):06}"
        login_id = self._save_code(email, code)
        minutes = CODE_LIFETIME // timedelta(minutes=1)

        self.mailer.send(
            to=email,
            subject="Your login code",
            text=f"Your login code is {code}\n\n"
            f"It works once and expires in {minutes} minutes. "
            "If you did not ask for it, ignore this email.\n",
        )

        return login_id

    def _save_code(self, email: str, code: str) -> UUID:
        """Store a hashed code. Calls for the same email run one at a time."""
        with self.pool.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (email,))
            conn.execute("DELETE FROM login_codes WHERE created_at < now() - interval '1 day'")

            recent = conn.execute(
                """
                SELECT count(*) FROM login_codes
                WHERE email = %s AND created_at > now() - interval '1 hour'
                """,
                (email,),
            ).fetchone()
            if recent is not None and recent[0] >= MAX_CODES_PER_HOUR:
                raise TooManyCodes

            row = conn.execute(
                """
                INSERT INTO login_codes (email, code_hash, expires_at)
                VALUES (%s, %s, now() + %s)
                RETURNING id
                """,
                (email, self._hash_code(code), CODE_LIFETIME),
            ).fetchone()
            if row is None:
                raise RuntimeError("INSERT returned no row")

            return row[0]

    def log_in(self, login_id: UUID, code: str) -> NewSession | None:
        """
        Exchange a code for a session, creating the user on first login.

        Every call counts towards `MAX_ATTEMPTS_PER_CODE`. Concurrent calls for the same login ID
        run one at a time.

        Returns:
            The new session, or None if the code is wrong, used, expired or out of attempts.
        """
        with self.pool.connection() as conn:
            row = conn.execute(
                """
                UPDATE login_codes SET attempts = attempts + 1
                WHERE id = %s AND used_at IS NULL AND expires_at > now() AND attempts < %s
                RETURNING email, code_hash
                """,
                (login_id, MAX_ATTEMPTS_PER_CODE),
            ).fetchone()
            if row is None:
                return None

            email, code_hash = row
            if not hmac.compare_digest(code_hash, self._hash_code(code)):
                return None

            conn.execute("UPDATE login_codes SET used_at = now() WHERE id = %s", (login_id,))

            with conn.cursor(row_factory=class_row(User)) as cur:
                user = cur.execute(
                    """
                    INSERT INTO users (email) VALUES (%s)
                    ON CONFLICT (lower(email)) DO UPDATE SET email = users.email
                    RETURNING id, email
                    """,
                    (email,),
                ).fetchone()

            if user is None:
                raise RuntimeError("INSERT returned no row")

            token = secrets.token_urlsafe(32)

            conn.execute(
                "DELETE FROM sessions WHERE user_id = %s AND expires_at <= now()", (user.id,)
            )

            conn.execute(
                """
                INSERT INTO sessions (token_hash, user_id, expires_at)
                VALUES (%s, %s, now() + %s)
                """,
                (hash_token(token), user.id, SESSION_LIFETIME),
            )

            return NewSession(token=token, user=user)

    def find_user(self, token: str) -> User | None:
        """Return the user who owns an unexpired session, or None."""
        with self.pool.connection() as conn, conn.cursor(row_factory=class_row(User)) as cur:
            return cur.execute(
                """
                SELECT users.id, users.email
                FROM sessions JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = %s AND sessions.expires_at > now()
                """,
                (hash_token(token),),
            ).fetchone()

    def log_out(self, token: str) -> None:
        """Delete the session. Does nothing if it does not exist."""
        with self.pool.connection() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = %s", (hash_token(token),))

    def _hash_code(self, code: str) -> bytes:
        """Return the HMAC-SHA256 of a login code, keyed with `secret_key`."""
        return hmac.digest(self.secret_key.encode(), code.encode(), "sha256")


def hash_token(token: str) -> bytes:
    """Return the SHA-256 of a session token."""
    return hashlib.sha256(token.encode()).digest()

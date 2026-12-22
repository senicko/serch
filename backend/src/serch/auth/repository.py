from datetime import timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.rows import class_row, scalar_row

from serch.auth.models import LoginCode, User
from serch.db import one


class AuthRepository:
    """Login codes, sessions and users. Never commits."""

    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def lock_email(self, email: str) -> None:
        """Block other transactions that lock the same email until this one ends."""

        self._connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (email,))

    def delete_codes_older_than(self, age: timedelta) -> None:
        self._connection.execute("DELETE FROM login_codes WHERE created_at < now() - %s", (age,))

    def count_codes_since(self, email: str, age: timedelta) -> int:
        """Count the codes created for an email within the last `age`."""

        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(
                "SELECT count(*) FROM login_codes WHERE email = %s AND created_at > now() - %s",
                (email, age),
            )

            return one(cursor.fetchone())

    def add_code(self, email: str, code_hash: bytes, lifetime: timedelta) -> UUID:
        """Store a login code and return its login ID."""

        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(
                """
                INSERT INTO login_codes (email, code_hash, expires_at)
                VALUES (%s, %s, now() + %s)
                RETURNING id
                """,
                (email, code_hash, lifetime),
            )

            return one(cursor.fetchone())

    def claim_attempt(self, login_id: UUID, max_attempts: int) -> LoginCode | None:
        """Count one login attempt and lock the code until the transaction ends.

        Returns:
            The code, or None if it is unknown, used, expired or out of attempts.
        """

        with self._connection.cursor(row_factory=class_row(LoginCode)) as cursor:
            return cursor.execute(
                """
                UPDATE login_codes SET attempts = attempts + 1
                WHERE id = %s AND used_at IS NULL AND expires_at > now() AND attempts < %s
                RETURNING email, code_hash
                """,
                (login_id, max_attempts),
            ).fetchone()

    def mark_code_used(self, login_id: UUID) -> None:
        self._connection.execute(
            "UPDATE login_codes SET used_at = now() WHERE id = %s", (login_id,)
        )

    def get_or_create_user(self, email: str) -> User:
        """Return the user with this email, ignoring case, creating it if needed."""

        with self._connection.cursor(row_factory=class_row(User)) as cursor:
            cursor.execute(
                """
                INSERT INTO users (email) VALUES (%s)
                ON CONFLICT (lower(email)) DO UPDATE SET email = users.email
                RETURNING id, email
                """,
                (email,),
            )

            return one(cursor.fetchone())

    def add_session(self, user_id: UUID, token_hash: bytes, lifetime: timedelta) -> None:
        self._connection.execute(
            """
            INSERT INTO sessions (token_hash, user_id, expires_at)
            VALUES (%s, %s, now() + %s)
            """,
            (token_hash, user_id, lifetime),
        )

    def find_session_user(self, token_hash: bytes) -> User | None:
        """Return the user who owns an unexpired session, or None."""

        with self._connection.cursor(row_factory=class_row(User)) as cursor:
            return cursor.execute(
                """
                SELECT users.id, users.email
                FROM sessions JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = %s AND sessions.expires_at > now()
                """,
                (token_hash,),
            ).fetchone()

    def delete_session(self, token_hash: bytes) -> None:
        self._connection.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))

    def delete_expired_sessions(self, user_id: UUID) -> None:
        self._connection.execute(
            "DELETE FROM sessions WHERE user_id = %s AND expires_at <= now()", (user_id,)
        )

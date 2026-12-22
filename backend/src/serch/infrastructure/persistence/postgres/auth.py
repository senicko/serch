from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import Connection
from psycopg.rows import class_row, scalar_row

from serch.domain.auth.models import LoginCode, User
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork, require_row


class PostgresAuthRepo:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def lock_email(self, email: str) -> None:
        self._connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (email,))

    def delete_login_codes_older_than(self, age: timedelta) -> None:
        self._connection.execute("DELETE FROM login_codes WHERE created_at < now() - %s", (age,))

    def count_login_codes_since(self, email: str, age: timedelta) -> int:
        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(
                "SELECT count(*) FROM login_codes WHERE email = %s AND created_at > now() - %s",
                (email, age),
            )

            return require_row(cursor.fetchone())

    def add_login_code(self, email: str, code_hash: bytes, lifetime: timedelta) -> UUID:
        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(
                """
                INSERT INTO login_codes (email, code_hash, expires_at)
                VALUES (%s, %s, now() + %s)
                RETURNING id
                """,
                (email, code_hash, lifetime),
            )

            return require_row(cursor.fetchone())

    def claim_login_attempt(self, login_id: UUID, max_attempts: int) -> LoginCode | None:
        with self._connection.cursor(row_factory=class_row(LoginCode)) as cursor:
            return cursor.execute(
                """
                UPDATE login_codes SET attempts = attempts + 1
                WHERE id = %s AND used_at IS NULL AND expires_at > now() AND attempts < %s
                RETURNING email, code_hash
                """,
                (login_id, max_attempts),
            ).fetchone()

    def mark_login_code_used(self, login_id: UUID) -> None:
        self._connection.execute(
            "UPDATE login_codes SET used_at = now() WHERE id = %s", (login_id,)
        )

    def get_or_create_user(self, email: str) -> User:
        with self._connection.cursor(row_factory=class_row(User)) as cursor:
            cursor.execute(
                """
                INSERT INTO users (email) VALUES (%s)
                ON CONFLICT (lower(email)) DO UPDATE SET email = users.email
                RETURNING id, email
                """,
                (email,),
            )

            return require_row(cursor.fetchone())

    def add_session(self, user_id: UUID, token_hash: bytes, lifetime: timedelta) -> None:
        self._connection.execute(
            """
            INSERT INTO sessions (token_hash, user_id, expires_at)
            VALUES (%s, %s, now() + %s)
            """,
            (token_hash, user_id, lifetime),
        )

    def find_session_user(self, token_hash: bytes) -> User | None:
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


class PostgresAuthUnitOfWork(UnitOfWork):
    auth_repo: PostgresAuthRepo

    def __enter__(self) -> Self:
        super().__enter__()
        self.auth_repo = PostgresAuthRepo(self.connection)

        return self

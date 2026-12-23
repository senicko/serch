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
        sql = "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))"
        self._connection.execute(sql, (email,))

    def delete_login_codes_older_than(self, age: timedelta) -> None:
        sql = "DELETE FROM login_codes WHERE created_at < now() - %s"
        self._connection.execute(sql, (age,))

    def count_login_codes_since(self, email: str, age: timedelta) -> int:
        sql = "SELECT count(*) FROM login_codes WHERE email = %s AND created_at > now() - %s"

        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(sql, (email, age))

            return require_row(cursor.fetchone())

    def add_login_code(self, email: str, code_hash: bytes, lifetime: timedelta) -> UUID:
        sql = """
        INSERT INTO login_codes (email, code_hash, expires_at)
        VALUES (%s, %s, now() + %s)
        RETURNING id
        """

        with self._connection.cursor(row_factory=scalar_row) as cursor:
            cursor.execute(sql, (email, code_hash, lifetime))

            return require_row(cursor.fetchone())

    def claim_login_attempt(self, login_id: UUID, max_attempts: int) -> LoginCode | None:
        sql = """
        UPDATE login_codes SET attempts = attempts + 1
        WHERE id = %s AND used_at IS NULL AND expires_at > now() AND attempts < %s
        RETURNING email, code_hash
        """

        with self._connection.cursor(row_factory=class_row(LoginCode)) as cursor:
            return cursor.execute(sql, (login_id, max_attempts)).fetchone()

    def mark_login_code_used(self, login_id: UUID) -> None:
        sql = "UPDATE login_codes SET used_at = now() WHERE id = %s"
        self._connection.execute(sql, (login_id,))

    def get_or_create_user(self, email: str) -> User:
        sql = """
        INSERT INTO users (email) VALUES (%s)
        ON CONFLICT (lower(email)) DO UPDATE SET email = users.email
        RETURNING id, email
        """

        with self._connection.cursor(row_factory=class_row(User)) as cursor:
            cursor.execute(sql, (email,))

            return require_row(cursor.fetchone())

    def add_session(self, user_id: UUID, token_hash: bytes, lifetime: timedelta) -> None:
        sql = """
        INSERT INTO sessions (token_hash, user_id, expires_at)
        VALUES (%s, %s, now() + %s)
        """

        self._connection.execute(sql, (token_hash, user_id, lifetime))

    def find_session_user(self, token_hash: bytes) -> User | None:
        sql = """
        SELECT users.id, users.email
        FROM sessions JOIN users ON users.id = sessions.user_id
        WHERE sessions.token_hash = %s AND sessions.expires_at > now()
        """

        with self._connection.cursor(row_factory=class_row(User)) as cursor:
            return cursor.execute(sql, (token_hash,)).fetchone()

    def delete_session(self, token_hash: bytes) -> None:
        sql = "DELETE FROM sessions WHERE token_hash = %s"
        self._connection.execute(sql, (token_hash,))

    def delete_expired_sessions(self, user_id: UUID) -> None:
        sql = "DELETE FROM sessions WHERE user_id = %s AND expires_at <= now()"
        self._connection.execute(sql, (user_id,))


class PostgresAuthUnitOfWork(UnitOfWork):
    auth_repo: PostgresAuthRepo

    def __enter__(self) -> Self:
        super().__enter__()
        self.auth_repo = PostgresAuthRepo(self.connection)
        return self

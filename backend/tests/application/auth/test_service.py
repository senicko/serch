"""Check the login rules, using real Postgres and an in-memory mailer."""

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from psycopg_pool import ConnectionPool

from serch.application.auth.service import (
    MAX_ATTEMPTS_PER_CODE,
    MAX_CODES_PER_HOUR,
    AuthService,
    TooManyCodes,
)
from serch.domain.auth.models import NewSession, User
from serch.infrastructure.persistence.postgres.auth import (
    PostgresAuthRepository,
    PostgresAuthUnitOfWork,
)

EMAIL = "ada@example.com"


@dataclass
class MemoryMailer:
    sent: list[tuple[str, str]] = field(default_factory=list)

    def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append((to, text))

    def last_code(self) -> str:
        match = re.search(r"\b\d{6}\b", self.sent[-1][1])
        assert match is not None

        return match.group()


@pytest.fixture
def mailer() -> MemoryMailer:
    return MemoryMailer()


@pytest.fixture
def auth(pool: ConnectionPool, mailer: MemoryMailer) -> AuthService:
    return AuthService(lambda: PostgresAuthUnitOfWork(pool), mailer, "test-only-secret-key")


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


def token_for(auth: AuthService, mailer: MemoryMailer, email: str = EMAIL) -> str:
    login_id = auth.request_code(email)
    session = auth.log_in(login_id, mailer.last_code())
    assert session is not None

    return session.token


def test_first_login_creates_a_user_and_later_logins_reuse_it(
    auth: AuthService, mailer: MemoryMailer
) -> None:
    first = auth.find_user(token_for(auth, mailer, "Ada@Example.com"))
    second = auth.find_user(token_for(auth, mailer, "ada@example.com"))
    assert first is not None
    assert first.email == EMAIL
    assert first == second


def test_requesting_a_code_does_not_create_a_user(auth: AuthService, pool: ConnectionPool) -> None:
    auth.request_code(EMAIL)

    with pool.connection() as conn:
        assert conn.execute("SELECT count(*) FROM users").fetchone() == (0,)


def test_code_works_only_once(auth: AuthService, mailer: MemoryMailer) -> None:
    login_id = auth.request_code(EMAIL)
    code = mailer.last_code()
    assert auth.log_in(login_id, code) is not None
    assert auth.log_in(login_id, code) is None


def test_parallel_logins_cannot_share_a_code(auth: AuthService, mailer: MemoryMailer) -> None:
    login_id = auth.request_code(EMAIL)
    code = mailer.last_code()

    with ThreadPoolExecutor(5) as threads:
        results = list(threads.map(lambda _: auth.log_in(login_id, code), range(5)))

    assert sum(result is not None for result in results) == 1


def test_code_stops_working_after_too_many_wrong_guesses(
    auth: AuthService, mailer: MemoryMailer
) -> None:
    login_id = auth.request_code(EMAIL)
    code = mailer.last_code()

    for _ in range(MAX_ATTEMPTS_PER_CODE):
        assert auth.log_in(login_id, wrong(code)) is None

    assert auth.log_in(login_id, code) is None


def test_failed_login_leaves_the_code_usable(
    auth: AuthService, mailer: MemoryMailer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise ConnectionError

    login_id = auth.request_code(EMAIL)

    with monkeypatch.context() as patch:
        patch.setattr(PostgresAuthRepository, "add_session", fail)

        with pytest.raises(ConnectionError):
            auth.log_in(login_id, mailer.last_code())

    assert auth.log_in(login_id, mailer.last_code()) is not None


def test_expired_code_is_rejected(
    auth: AuthService, mailer: MemoryMailer, pool: ConnectionPool
) -> None:
    login_id = auth.request_code(EMAIL)

    with pool.connection() as conn:
        conn.execute("UPDATE login_codes SET expires_at = now()")

    assert auth.log_in(login_id, mailer.last_code()) is None


def test_code_needs_its_own_login_id(auth: AuthService, mailer: MemoryMailer) -> None:
    auth.request_code(EMAIL)
    assert auth.log_in(uuid4(), mailer.last_code()) is None


def test_parallel_requests_cannot_pass_the_hourly_limit(auth: AuthService) -> None:
    def request(_: int) -> UUID | None:
        try:
            return auth.request_code(EMAIL)
        except TooManyCodes:
            return None

    with ThreadPoolExecutor(8) as threads:
        results = list(threads.map(request, range(MAX_CODES_PER_HOUR + 3)))

    assert sum(result is not None for result in results) == MAX_CODES_PER_HOUR
    auth.request_code("someone.else@example.com")


def test_logging_out_ends_only_that_session(auth: AuthService, mailer: MemoryMailer) -> None:
    laptop, phone = token_for(auth, mailer), token_for(auth, mailer)
    auth.log_out(laptop)
    assert auth.find_user(laptop) is None
    assert auth.find_user(phone) is not None


def test_expired_session_is_rejected(
    auth: AuthService, mailer: MemoryMailer, pool: ConnectionPool
) -> None:
    token = token_for(auth, mailer)

    with pool.connection() as conn:
        conn.execute("UPDATE sessions SET expires_at = now() - %s", (timedelta(seconds=1),))

    assert auth.find_user(token) is None


def test_codes_and_tokens_are_not_stored_in_plain_text(
    auth: AuthService, mailer: MemoryMailer, pool: ConnectionPool
) -> None:
    token = token_for(auth, mailer)

    with pool.connection() as conn:
        code_row = conn.execute("SELECT code_hash FROM login_codes").fetchone()
        token_row = conn.execute("SELECT token_hash FROM sessions").fetchone()

    assert code_row is not None
    assert token_row is not None
    assert mailer.last_code().encode() not in code_row[0]
    assert token.encode() not in token_row[0]


def test_session_token_is_hidden_from_logs() -> None:
    session = NewSession("secret-token", User(uuid4(), "ada@example.com"))
    assert "secret-token" not in repr(session)


def test_secret_key_is_hidden_from_logs() -> None:
    unused = cast(Any, None)
    assert "secret-key" not in repr(AuthService(unused, unused, "secret-key"))

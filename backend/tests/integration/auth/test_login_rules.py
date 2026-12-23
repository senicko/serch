import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from psycopg_pool import ConnectionPool

from serch.application.auth.ports import AuthService
from serch.application.auth.service import LoginCodeAuthService
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.infrastructure.persistence.postgres.auth import (
    PostgresAuthRepo,
    PostgresAuthUnitOfWork,
)

EMAIL = "ada@example.com"


@dataclass
class MemoryMailer:
    sent: list[tuple[str, str]] = field(default_factory=list)

    def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append((to, text))

    def get_last_login_code(self) -> str:
        match = re.search(r"\b\d{6}\b", self.sent[-1][1])
        assert match is not None
        return match.group()


@pytest.fixture
def mailer() -> MemoryMailer:
    return MemoryMailer()


@pytest.fixture
def auth_service(pool: ConnectionPool, mailer: MemoryMailer) -> AuthService:
    return LoginCodeAuthService(
        lambda: PostgresAuthUnitOfWork(pool), mailer, "test-only-secret-key"
    )


def make_wrong_code(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


def log_in_with_new_code(
    auth_service: AuthService, mailer: MemoryMailer, email: str = EMAIL
) -> str:
    login_id = auth_service.request_login_code(email)
    session = auth_service.log_in(login_id, mailer.get_last_login_code())
    assert session is not None
    return session.token


def age_login_codes(pool: ConnectionPool, age: timedelta) -> None:
    """Move the stored times of all login codes into the past."""

    sql = "UPDATE login_codes SET created_at = created_at - %s, expires_at = expires_at - %s"

    with pool.connection() as conn:
        conn.execute(sql, (age, age))


def test_first_login_creates_a_user_and_later_logins_reuse_it(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    first = auth_service.find_user(log_in_with_new_code(auth_service, mailer, "Ada@Example.com"))
    second = auth_service.find_user(log_in_with_new_code(auth_service, mailer, "ada@example.com"))
    assert first is not None
    assert first.email == EMAIL
    assert first == second


def test_requesting_a_code_does_not_create_a_user(
    auth_service: AuthService, pool: ConnectionPool
) -> None:
    auth_service.request_login_code(EMAIL)

    sql = "SELECT count(*) FROM users"

    with pool.connection() as conn:
        assert conn.execute(sql).fetchone() == (0,)


def test_code_works_only_once(auth_service: AuthService, mailer: MemoryMailer) -> None:
    login_id = auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()
    assert auth_service.log_in(login_id, code) is not None
    assert auth_service.log_in(login_id, code) is None


def test_parallel_logins_cannot_share_a_code(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    login_id = auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()

    with ThreadPoolExecutor(5) as threads:
        results = list(threads.map(lambda _: auth_service.log_in(login_id, code), range(5)))

    assert sum(result is not None for result in results) == 1


@pytest.mark.parametrize(("wrong_guesses", "is_code_usable"), [(4, True), (5, False)])
def test_code_stops_working_after_five_wrong_guesses(
    auth_service: AuthService, mailer: MemoryMailer, wrong_guesses: int, is_code_usable: bool
) -> None:
    login_id = auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()

    for _ in range(wrong_guesses):
        assert auth_service.log_in(login_id, make_wrong_code(code)) is None

    assert (auth_service.log_in(login_id, code) is not None) == is_code_usable


def test_failed_login_leaves_the_code_usable(
    auth_service: AuthService, mailer: MemoryMailer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise ConnectionError

    login_id = auth_service.request_login_code(EMAIL)

    with monkeypatch.context() as patch:
        patch.setattr(PostgresAuthRepo, "add_session", fail)

        with pytest.raises(ConnectionError):
            auth_service.log_in(login_id, mailer.get_last_login_code())

    assert auth_service.log_in(login_id, mailer.get_last_login_code()) is not None


@pytest.mark.parametrize(("minutes", "is_code_usable"), [(9, True), (10, False)])
def test_code_expires_after_ten_minutes(
    auth_service: AuthService,
    mailer: MemoryMailer,
    pool: ConnectionPool,
    minutes: int,
    is_code_usable: bool,
) -> None:
    login_id = auth_service.request_login_code(EMAIL)
    age_login_codes(pool, timedelta(minutes=minutes))
    session = auth_service.log_in(login_id, mailer.get_last_login_code())
    assert (session is not None) == is_code_usable


def test_code_needs_its_own_login_id(auth_service: AuthService, mailer: MemoryMailer) -> None:
    auth_service.request_login_code(EMAIL)
    assert auth_service.log_in(uuid4(), mailer.get_last_login_code()) is None


def test_code_cannot_be_verified_with_another_secret_key(
    auth_service: AuthService, mailer: MemoryMailer, pool: ConnectionPool
) -> None:
    other_auth_service = LoginCodeAuthService(
        lambda: PostgresAuthUnitOfWork(pool), mailer, "another-test-secret-key"
    )
    login_id = auth_service.request_login_code(EMAIL)
    assert other_auth_service.log_in(login_id, mailer.get_last_login_code()) is None


def test_parallel_requests_cannot_pass_the_hourly_limit(auth_service: AuthService) -> None:
    def request(_: int) -> UUID | None:
        try:
            return auth_service.request_login_code(EMAIL)
        except TooManyLoginCodesError:
            return None

    with ThreadPoolExecutor(8) as threads:
        results = list(threads.map(request, range(8)))

    assert sum(result is not None for result in results) == 5
    auth_service.request_login_code("someone.else@example.com")


def test_new_code_can_be_requested_an_hour_after_the_limit_was_reached(
    auth_service: AuthService, pool: ConnectionPool
) -> None:
    for _ in range(5):
        auth_service.request_login_code(EMAIL)

    age_login_codes(pool, timedelta(minutes=59))

    with pytest.raises(TooManyLoginCodesError):
        auth_service.request_login_code(EMAIL)

    age_login_codes(pool, timedelta(minutes=1))
    auth_service.request_login_code(EMAIL)


def test_logging_in_on_another_device_keeps_the_first_session(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    laptop = log_in_with_new_code(auth_service, mailer)
    log_in_with_new_code(auth_service, mailer)
    assert auth_service.find_user(laptop) is not None


def test_logging_out_ends_only_that_session(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    laptop = log_in_with_new_code(auth_service, mailer)
    phone = log_in_with_new_code(auth_service, mailer)
    auth_service.log_out(laptop)
    assert auth_service.find_user(laptop) is None
    assert auth_service.find_user(phone) is not None


@pytest.mark.parametrize(("days", "is_logged_in"), [(29, True), (30, False)])
def test_session_expires_after_thirty_days(
    auth_service: AuthService,
    mailer: MemoryMailer,
    pool: ConnectionPool,
    days: int,
    is_logged_in: bool,
) -> None:
    token = log_in_with_new_code(auth_service, mailer)

    sql = "UPDATE sessions SET expires_at = expires_at - %s"

    with pool.connection() as conn:
        conn.execute(sql, (timedelta(days=days),))

    assert (auth_service.find_user(token) is not None) == is_logged_in


def test_codes_and_tokens_are_not_stored_in_plain_text(
    auth_service: AuthService, mailer: MemoryMailer, pool: ConnectionPool
) -> None:
    token = log_in_with_new_code(auth_service, mailer)

    login_code_sql = "SELECT code_hash FROM login_codes"
    session_sql = "SELECT token_hash FROM sessions"

    with pool.connection() as conn:
        code_row = conn.execute(login_code_sql).fetchone()
        token_row = conn.execute(session_sql).fetchone()

    assert code_row is not None
    assert token_row is not None
    assert mailer.get_last_login_code().encode() not in code_row[0]
    assert token.encode() not in token_row[0]

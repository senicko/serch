import asyncio
import re
from dataclasses import dataclass, field
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.application.auth.ports import AuthService
from serch.application.auth.service import LoginCodeAuthService
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.infrastructure.persistence.postgres.auth import (
    PostgresAuthRepo,
    PostgresAuthUnitOfWork,
)
from tests.integration.support.connections import open_connections

EMAIL = "ada@example.com"


@dataclass
class MemoryMailer:
    sent: list[tuple[str, str]] = field(default_factory=list)

    async def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append((to, text))

    def get_last_login_code(self) -> str:
        match = re.search(r"\b\d{6}\b", self.sent[-1][1])
        assert match is not None
        return match.group()


@pytest.fixture
def mailer() -> MemoryMailer:
    return MemoryMailer()


@pytest.fixture
def auth_service(pool: AsyncConnectionPool, mailer: MemoryMailer) -> AuthService:
    return LoginCodeAuthService(
        lambda: PostgresAuthUnitOfWork(pool), mailer, "test-only-secret-key"
    )


def make_wrong_code(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06}"


async def log_in_with_new_code(
    auth_service: AuthService, mailer: MemoryMailer, email: str = EMAIL
) -> str:
    login_id = await auth_service.request_login_code(email)
    session = await auth_service.log_in(login_id, mailer.get_last_login_code())
    assert session is not None
    return session.token


async def age_login_codes(pool: AsyncConnectionPool, age: timedelta) -> None:
    """Move the stored times of all login codes into the past."""

    sql = "UPDATE login_codes SET created_at = created_at - %s, expires_at = expires_at - %s"

    async with pool.connection() as conn:
        await conn.execute(sql, (age, age))


async def test_first_login_creates_a_user_and_later_logins_reuse_it(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    first_token = await log_in_with_new_code(auth_service, mailer, "Ada@Example.com")
    second_token = await log_in_with_new_code(auth_service, mailer, "ada@example.com")
    first = await auth_service.find_user(first_token)
    second = await auth_service.find_user(second_token)
    assert first is not None
    assert first.email == EMAIL
    assert first == second


async def test_requesting_a_code_does_not_create_a_user(
    auth_service: AuthService, pool: AsyncConnectionPool
) -> None:
    await auth_service.request_login_code(EMAIL)

    sql = "SELECT count(*) FROM users"

    async with pool.connection() as conn:
        cursor = await conn.execute(sql)
        assert await cursor.fetchone() == (0,)


async def test_code_works_only_once(auth_service: AuthService, mailer: MemoryMailer) -> None:
    login_id = await auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()
    assert await auth_service.log_in(login_id, code) is not None
    assert await auth_service.log_in(login_id, code) is None


async def test_parallel_logins_cannot_share_a_code(
    auth_service: AuthService, mailer: MemoryMailer, pool: AsyncConnectionPool
) -> None:
    login_id = await auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()
    await open_connections(pool, 5)
    results = await asyncio.gather(*(auth_service.log_in(login_id, code) for _ in range(5)))

    assert sum(result is not None for result in results) == 1


@pytest.mark.parametrize(("wrong_guesses", "is_code_usable"), [(4, True), (5, False)])
async def test_code_stops_working_after_five_wrong_guesses(
    auth_service: AuthService, mailer: MemoryMailer, wrong_guesses: int, is_code_usable: bool
) -> None:
    login_id = await auth_service.request_login_code(EMAIL)
    code = mailer.get_last_login_code()

    for _ in range(wrong_guesses):
        assert await auth_service.log_in(login_id, make_wrong_code(code)) is None

    assert (await auth_service.log_in(login_id, code) is not None) == is_code_usable


async def test_failed_login_leaves_the_code_usable(
    auth_service: AuthService, mailer: MemoryMailer, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(*_: object) -> None:
        raise ConnectionError

    login_id = await auth_service.request_login_code(EMAIL)

    with monkeypatch.context() as patch:
        patch.setattr(PostgresAuthRepo, "add_session", fail)

        with pytest.raises(ConnectionError):
            await auth_service.log_in(login_id, mailer.get_last_login_code())

    assert await auth_service.log_in(login_id, mailer.get_last_login_code()) is not None


@pytest.mark.parametrize(("minutes", "is_code_usable"), [(9, True), (10, False)])
async def test_code_expires_after_ten_minutes(
    auth_service: AuthService,
    mailer: MemoryMailer,
    pool: AsyncConnectionPool,
    minutes: int,
    is_code_usable: bool,
) -> None:
    login_id = await auth_service.request_login_code(EMAIL)
    await age_login_codes(pool, timedelta(minutes=minutes))
    session = await auth_service.log_in(login_id, mailer.get_last_login_code())
    assert (session is not None) == is_code_usable


async def test_code_needs_its_own_login_id(auth_service: AuthService, mailer: MemoryMailer) -> None:
    await auth_service.request_login_code(EMAIL)
    assert await auth_service.log_in(uuid4(), mailer.get_last_login_code()) is None


async def test_code_cannot_be_verified_with_another_secret_key(
    auth_service: AuthService, mailer: MemoryMailer, pool: AsyncConnectionPool
) -> None:
    other_auth_service = LoginCodeAuthService(
        lambda: PostgresAuthUnitOfWork(pool), mailer, "another-test-secret-key"
    )
    login_id = await auth_service.request_login_code(EMAIL)
    assert await other_auth_service.log_in(login_id, mailer.get_last_login_code()) is None


async def test_parallel_requests_cannot_pass_the_hourly_limit(
    auth_service: AuthService, pool: AsyncConnectionPool
) -> None:
    async def request() -> UUID | None:
        try:
            return await auth_service.request_login_code(EMAIL)
        except TooManyLoginCodesError:
            return None

    await open_connections(pool, 8)
    results = await asyncio.gather(*(request() for _ in range(8)))

    assert sum(result is not None for result in results) == 5
    await auth_service.request_login_code("someone.else@example.com")


async def test_new_code_can_be_requested_an_hour_after_the_limit_was_reached(
    auth_service: AuthService, pool: AsyncConnectionPool
) -> None:
    for _ in range(5):
        await auth_service.request_login_code(EMAIL)

    await age_login_codes(pool, timedelta(minutes=59))

    with pytest.raises(TooManyLoginCodesError):
        await auth_service.request_login_code(EMAIL)

    await age_login_codes(pool, timedelta(minutes=1))
    await auth_service.request_login_code(EMAIL)


async def test_logging_in_on_another_device_keeps_the_first_session(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    laptop = await log_in_with_new_code(auth_service, mailer)
    await log_in_with_new_code(auth_service, mailer)
    assert await auth_service.find_user(laptop) is not None


async def test_logging_out_ends_only_that_session(
    auth_service: AuthService, mailer: MemoryMailer
) -> None:
    laptop = await log_in_with_new_code(auth_service, mailer)
    phone = await log_in_with_new_code(auth_service, mailer)
    await auth_service.log_out(laptop)
    assert await auth_service.find_user(laptop) is None
    assert await auth_service.find_user(phone) is not None


@pytest.mark.parametrize(("days", "is_logged_in"), [(29, True), (30, False)])
async def test_session_expires_after_thirty_days(
    auth_service: AuthService,
    mailer: MemoryMailer,
    pool: AsyncConnectionPool,
    days: int,
    is_logged_in: bool,
) -> None:
    token = await log_in_with_new_code(auth_service, mailer)

    sql = "UPDATE sessions SET expires_at = expires_at - %s"

    async with pool.connection() as conn:
        await conn.execute(sql, (timedelta(days=days),))

    assert (await auth_service.find_user(token) is not None) == is_logged_in


async def test_codes_and_tokens_are_not_stored_in_plain_text(
    auth_service: AuthService, mailer: MemoryMailer, pool: AsyncConnectionPool
) -> None:
    token = await log_in_with_new_code(auth_service, mailer)

    login_code_sql = "SELECT code_hash FROM login_codes"
    session_sql = "SELECT token_hash FROM sessions"

    async with pool.connection() as conn:
        code_row = await (await conn.execute(login_code_sql)).fetchone()
        token_row = await (await conn.execute(session_sql)).fetchone()

    assert code_row is not None
    assert token_row is not None
    assert mailer.get_last_login_code().encode() not in code_row[0]
    assert token.encode() not in token_row[0]

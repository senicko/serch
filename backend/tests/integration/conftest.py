import subprocess
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from asgi_lifespan import LifespanManager
from dramatiq.brokers.redis import RedisBroker
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis
from starlette.types import ASGIApp

from serch.cmd.server import app as serch_app
from serch.dependencies import load_settings
from serch.infrastructure.persistence.redis import event_log
from serch.infrastructure.persistence.redis.event_log import create_event_log_client
from serch.infrastructure.queue.dramatiq import create_redis_broker
from tests.support.clients import create_client

ROOT = Path(__file__).parents[2]


def run_dbmate(database_url: str, command: str) -> None:
    subprocess.run(
        ["dbmate", "--url", database_url, "--no-dump-schema", command],
        cwd=ROOT,
        check=True,
    )


@pytest.fixture(scope="session")
def migrated_database() -> str:
    """Recreate the test database and apply every migration."""

    database_url = load_settings().database_url
    if not urlsplit(database_url).path.endswith("_test"):
        pytest.exit("Refusing to drop a database whose name does not end in _test")

    run_dbmate(database_url, "drop")
    run_dbmate(database_url, "up")

    return database_url


@pytest.fixture
async def pool(migrated_database: str) -> AsyncIterator[AsyncConnectionPool]:
    """Pool for the test database. Everything stored is deleted after the test."""

    sql = """
    TRUNCATE
        users,
        login_codes,
        outbox_messages,
        document_deletions,
        langgraph.checkpoints,
        langgraph.checkpoint_blobs,
        langgraph.checkpoint_writes
    CASCADE
    """

    async with AsyncConnectionPool(migrated_database, min_size=1, max_size=10, open=False) as pool:
        yield pool

        async with pool.connection() as conn:
            await conn.execute(sql)


@pytest.fixture(scope="session")
def redis_url() -> str:
    """Address of the test database of Redis."""

    redis_url = load_settings().redis_url
    if urlsplit(redis_url).path in ("", "/", "/0"):
        pytest.exit("Refusing to use Redis database 0, which belongs to development")

    return redis_url


@pytest.fixture
async def redis(redis_url: str) -> AsyncIterator[Redis]:
    """Client for the event logs. Everything stored in Redis is deleted after the test."""

    async with create_event_log_client(redis_url) as redis:
        yield redis

        await redis.flushdb()


@pytest.fixture
def short_idle_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let readers of an event log notice at once that nothing was added."""

    monkeypatch.setattr(event_log, "IDLE_INTERVAL", timedelta(milliseconds=10))


@pytest.fixture
def broker(redis_url: str) -> Iterator[RedisBroker]:
    """The job queue. Everything stored in Redis is deleted before and after the test."""

    broker = create_redis_broker(redis_url)
    broker.client.flushdb()

    yield broker

    broker.client.flushdb()
    broker.client.close()


@pytest.fixture
async def app(pool: AsyncConnectionPool, redis: Redis) -> AsyncIterator[ASGIApp]:
    """The running app. It opens its own connections, and the fixtures clean up what it stores."""

    async with LifespanManager(serch_app) as manager:
        yield manager.app


@pytest.fixture
def client(app: ASGIApp) -> AsyncClient:
    return create_client(app)

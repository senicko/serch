import subprocess
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from asgi_lifespan import LifespanManager
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.dependencies import load_settings
from serch.main import app as serch_app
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

    sql = "TRUNCATE users, login_codes, outbox_messages CASCADE"

    async with AsyncConnectionPool(migrated_database, min_size=1, max_size=10, open=False) as pool:
        yield pool

        async with pool.connection() as conn:
            await conn.execute(sql)


@pytest.fixture
async def app(pool: AsyncConnectionPool) -> AsyncIterator[ASGIApp]:
    """The running app. It opens its own pool, and `pool` cleans up what it stores."""

    async with LifespanManager(serch_app) as manager:
        yield manager.app


@pytest.fixture
def client(app: ASGIApp) -> AsyncClient:
    return create_client(app)

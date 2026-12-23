import os
import subprocess
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from pydantic import SecretStr

from serch.bootstrap import WebProcess
from serch.config import Settings
from tests.integration.support.web import run_web
from tests.support.clients import create_client

ROOT = Path(__file__).parents[2]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://serch:serch@127.0.0.1:5432/serch_test?sslmode=disable",
)


def run_dbmate(*args: str) -> None:
    subprocess.run(
        ["dbmate", "--url", TEST_DATABASE_URL, "--no-dump-schema", *args],
        cwd=ROOT,
        check=True,
    )


@pytest.fixture(scope="session")
def migrated_database() -> str:
    """Recreate the test database and apply every migration."""

    if not urlsplit(TEST_DATABASE_URL).path.endswith("_test"):
        pytest.exit("Refusing to drop a database whose name does not end in _test")

    run_dbmate("drop")
    run_dbmate("up")

    return TEST_DATABASE_URL


@pytest.fixture
def settings(migrated_database: str) -> Settings:
    return Settings(
        database_url=migrated_database,
        secret_key=SecretStr("test-only-secret-key-0123456789abcdef"),
        smtp_host="127.0.0.1",
        smtp_port=1025,
        mail_from="serch@example.com",
        app_origin="https://app.serch.example.com:8443",
    )


@pytest.fixture
async def web(settings: Settings) -> AsyncIterator[WebProcess]:
    """Web process backed by the test database. All users and codes are deleted after the test."""

    sql = "TRUNCATE users, login_codes CASCADE"

    async with run_web(settings) as web:
        yield web

        async with web.pool.connection() as conn:
            await conn.execute(sql)


@pytest.fixture
def pool(web: WebProcess) -> AsyncConnectionPool:
    return web.pool


@pytest.fixture
def client(web: WebProcess) -> AsyncClient:
    return create_client(web.app)

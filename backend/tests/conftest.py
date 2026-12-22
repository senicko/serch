import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from flask.testing import FlaskClient
from psycopg_pool import ConnectionPool
from pydantic import SecretStr

from serch.bootstrap import WebProcess, build_web
from serch.config import Settings

ROOT = Path(__file__).parent.parent
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://serch:serch@127.0.0.1:5432/serch_test?sslmode=disable",
)


def dbmate(*args: str) -> None:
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

    dbmate("drop")
    dbmate("up")

    return TEST_DATABASE_URL


@pytest.fixture
def conn(migrated_database: str) -> Iterator[psycopg.Connection]:
    """Connection to the test database. Changes are rolled back after the test."""

    with psycopg.connect(migrated_database, connect_timeout=5) as connection:
        yield connection
        connection.rollback()


@pytest.fixture
def settings(migrated_database: str) -> Settings:
    return Settings(
        database_url=migrated_database,
        secret_key=SecretStr("test-only-secret-key-0123456789abcdef"),
        smtp_host="127.0.0.1",
        smtp_port=1025,
        mail_from="serch@example.com",
        app_origin="https://app.serch.localhost:8443",
    )


@pytest.fixture
def web(settings: Settings) -> Iterator[WebProcess]:
    """Web process backed by the test database. All users and codes are deleted after the test."""

    web = build_web(settings)
    yield web

    with web.pool.connection() as conn:
        conn.execute("TRUNCATE users, login_codes CASCADE")

    web.pool.close()


@pytest.fixture
def pool(web: WebProcess) -> ConnectionPool:
    return web.pool


@pytest.fixture
def client(web: WebProcess) -> FlaskClient:
    return web.app.test_client()

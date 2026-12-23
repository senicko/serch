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

ROOT = Path(__file__).parents[2]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://serch_app:serch@127.0.0.1:5432/serch_test?sslmode=disable",
)
TEST_MIGRATION_DATABASE_URL = os.environ.get(
    "TEST_MIGRATION_DATABASE_URL",
    "postgresql://serch_owner:serch@127.0.0.1:5432/serch_test?sslmode=disable",
)


def run_dbmate(*args: str) -> None:
    subprocess.run(
        ["dbmate", "--url", TEST_MIGRATION_DATABASE_URL, "--no-dump-schema", *args],
        cwd=ROOT,
        check=True,
    )


@pytest.fixture(scope="session")
def migrated_database() -> str:
    """Recreate the test database as its owner and return the URL for the app's role."""

    if not urlsplit(TEST_MIGRATION_DATABASE_URL).path.endswith("_test"):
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
def web(settings: Settings) -> Iterator[WebProcess]:
    """Web process backed by the test database. All users and codes are deleted after the test."""

    web = build_web(settings)
    yield web

    sql = "TRUNCATE users, login_codes CASCADE"

    with psycopg.connect(TEST_MIGRATION_DATABASE_URL) as conn:
        conn.execute(sql)

    web.pool.close()


@pytest.fixture
def pool(web: WebProcess) -> ConnectionPool:
    return web.pool


@pytest.fixture
def client(web: WebProcess) -> FlaskClient:
    return web.app.test_client()

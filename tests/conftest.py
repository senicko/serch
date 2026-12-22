import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest

ROOT = Path(__file__).parent.parent
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://research:research@127.0.0.1:5432/research_test?sslmode=disable",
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
    """Give each test a connection whose changes are undone afterwards."""
    with psycopg.connect(migrated_database, connect_timeout=5) as connection:
        yield connection
        connection.rollback()

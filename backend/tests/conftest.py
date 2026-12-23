import pytest


@pytest.fixture
def anyio_backend() -> str:
    """Run async tests on asyncio, because psycopg does not support trio."""

    return "asyncio"

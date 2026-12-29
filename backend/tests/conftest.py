import os

import pytest

TEST_SETTINGS = {
    "DATABASE_URL": os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql://serch:serch@127.0.0.1:5432/serch_test?sslmode=disable",
    ),
    "REDIS_URL": os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6380/1"),
    "S3_ENDPOINT_URL": "http://127.0.0.1:8333",
    "S3_REGION": "us-east-1",
    "S3_BUCKET": "serch-test",
    "S3_ACCESS_KEY_ID": "serch",
    "S3_SECRET_ACCESS_KEY": "serch-local",
    "OPENROUTER_API_KEY": "test-key",
    "MODEL_CHAT": "test/chat",
    "MODEL_TITLE": "test/title",
    "MODEL_EMBEDDING": "test/embedding",
    "SECRET_KEY": "test-only-secret-key-0123456789abcdef",
    "SMTP_HOST": "127.0.0.1",
    "SMTP_PORT": "1025",
    "MAIL_FROM": "serch@example.com",
    "APP_ORIGIN": "https://app.serch.example.com:8443",
    "IS_API_REFERENCE_ENABLED": "false",
}
"""Every setting, so that no test depends on the developer's `.env`."""

os.environ.update(TEST_SETTINGS)


@pytest.fixture
def anyio_backend() -> str:
    """Run async tests on asyncio, because psycopg does not support trio."""

    return "asyncio"

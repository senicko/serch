from collections.abc import AsyncIterator

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.config import FileStorageSettings
from serch.infrastructure.storage.s3 import S3FileStorage, open_s3_file_storage
from tests.integration.support.users import create_logged_in_client


@pytest.fixture
async def ada(app: ASGIApp, pool: AsyncConnectionPool) -> AsyncClient:
    return (await create_logged_in_client(app, pool, "ada@example.com"))[1]


@pytest.fixture
async def bob(app: ASGIApp, pool: AsyncConnectionPool) -> AsyncClient:
    return (await create_logged_in_client(app, pool, "bob@example.com"))[1]


@pytest.fixture
async def project_id(ada: AsyncClient) -> str:
    """ID of a project that belongs to Ada."""

    return (await ada.post("/projects", json={"name": "Attention"})).json()["project"]["id"]


@pytest.fixture
async def file_storage() -> AsyncIterator[S3FileStorage]:
    """The storage that the app uses."""

    settings = FileStorageSettings()

    async with open_s3_file_storage(
        settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_bucket,
        settings.s3_access_key_id,
        settings.s3_secret_access_key.get_secret_value(),
    ) as file_storage:
        yield file_storage


@pytest.fixture(autouse=True)
async def delete_uploaded_files(
    pool: AsyncConnectionPool, file_storage: S3FileStorage
) -> AsyncIterator[None]:
    """Delete the files of all documents after the test."""

    sql = """
    SELECT 'documents/' || id || '/' || name FROM documents
    CROSS JOIN unnest(ARRAY['original.pdf', 'parsed.json', 'chunks.json']) AS name
    UNION
    SELECT key FROM file_deletions
    """

    yield

    async with pool.connection() as conn:
        rows = await (await conn.execute(sql)).fetchall()

    for (key,) in rows:
        await file_storage.delete(key)

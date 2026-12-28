from collections.abc import AsyncIterator
from uuid import uuid4

import lancedb
import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.config import FileStorageSettings
from serch.infrastructure.persistence.lancedb.chunks import (
    LanceChunkIndex,
    open_lance_chunk_index,
)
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
    SELECT 'documents/' || id || '/' || name
    FROM (SELECT id FROM documents UNION SELECT document_id FROM document_deletions) AS documents
    CROSS JOIN unnest(ARRAY['original.pdf', 'parsed.json', 'chunks.json']) AS name
    """

    yield

    async with pool.connection() as conn:
        rows = await (await conn.execute(sql)).fetchall()

    for (key,) in rows:
        await file_storage.delete(key)


@pytest.fixture
async def chunk_index() -> AsyncIterator[LanceChunkIndex]:
    """An empty index in the test bucket, which is deleted after the test."""

    settings = FileStorageSettings()
    model = f"test-{uuid4()}"

    async with open_lance_chunk_index(
        model,
        settings.s3_endpoint_url,
        settings.s3_region,
        settings.s3_bucket,
        settings.s3_access_key_id,
        settings.s3_secret_access_key.get_secret_value(),
    ) as chunk_index:
        yield chunk_index

        connection = await lancedb.connect_async(
            chunk_index._uri, storage_options=chunk_index._storage_options
        )
        await connection.drop_table(f"chunks-{model}", ignore_missing=True)
        connection.close()

from collections.abc import Callable
from datetime import timedelta
from unittest.mock import create_autospec

import pytest
from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool

from serch.application.documents.sweeper import DocumentSweeperService
from serch.application.files.ports import FileStorage
from serch.domain.files.errors import FileStorageUnavailableError, StoredFileNotFoundError
from serch.infrastructure.persistence.postgres.documents import PostgresDocumentUnitOfWork
from serch.infrastructure.storage.s3 import S3FileStorage
from tests.integration.support.documents import (
    list_file_deletions,
    read_document_rows,
    start_upload,
    upload_document,
)

PDF = b"%PDF-1.7 attention"


@pytest.fixture
def create_sweeper(pool: AsyncConnectionPool) -> Callable[[FileStorage], DocumentSweeperService]:
    return lambda storage: DocumentSweeperService(lambda: PostgresDocumentUnitOfWork(pool), storage)


async def let_deletions_wait(pool: AsyncConnectionPool, duration: timedelta) -> None:
    """Move the times of all file deletions into the past."""

    sql = "UPDATE file_deletions SET delete_after = delete_after - %s"

    async with pool.connection() as conn:
        await conn.execute(sql, (duration,))


async def test_file_outlives_its_document_until_no_upload_can_bring_it_back(
    ada: AsyncClient,
    pool: AsyncConnectionPool,
    project_id: str,
    file_storage: S3FileStorage,
    create_sweeper: Callable[[FileStorage], DocumentSweeperService],
) -> None:
    sweeper = create_sweeper(file_storage)
    document_id = await upload_document(ada, project_id, PDF)
    key = f"documents/{document_id}/original.pdf"

    assert (await ada.delete(f"/documents/{document_id}")).status_code == 204
    assert await read_document_rows(pool) == []

    await let_deletions_wait(pool, timedelta(minutes=74))
    assert await sweeper.delete_unneeded_files() == 0
    assert await file_storage.read(key) == PDF

    await let_deletions_wait(pool, timedelta(minutes=2))
    assert await sweeper.delete_unneeded_files() == 3
    assert await list_file_deletions(pool) == []

    with pytest.raises(StoredFileNotFoundError):
        await file_storage.read(key)


async def test_only_uploads_without_a_file_for_a_day_are_deleted(
    ada: AsyncClient,
    pool: AsyncConnectionPool,
    project_id: str,
    file_storage: S3FileStorage,
    create_sweeper: Callable[[FileStorage], DocumentSweeperService],
) -> None:
    uploaded_id = await upload_document(ada, project_id, PDF)
    abandoned = (await start_upload(ada, project_id, b"%PDF abandoned")).json()["document"]
    recent = (await start_upload(ada, project_id, b"%PDF recent")).json()["document"]

    sql = "UPDATE documents SET created_at = now() - %s WHERE id = ANY(%s::uuid[])"

    async with pool.connection() as conn:
        await conn.execute(sql, (timedelta(hours=25), [uploaded_id, abandoned["id"]]))
        await conn.execute(sql, (timedelta(hours=23), [recent["id"]]))

    await create_sweeper(file_storage).delete_abandoned_uploads()

    assert {str(row[0]) for row in await read_document_rows(pool)} == {uploaded_id, recent["id"]}
    assert await list_file_deletions(pool) == [
        f"documents/{abandoned['id']}/chunks.json",
        f"documents/{abandoned['id']}/original.pdf",
        f"documents/{abandoned['id']}/parsed.json",
    ]


async def test_files_are_not_forgotten_while_the_storage_is_unavailable(
    pool: AsyncConnectionPool,
    create_sweeper: Callable[[FileStorage], DocumentSweeperService],
) -> None:
    async with PostgresDocumentUnitOfWork(pool) as uow:
        await uow.file_deletion_repo.add_deletion("first", timedelta(minutes=-2))
        await uow.file_deletion_repo.add_deletion("second", timedelta(minutes=-1))
        await uow.commit()

    file_storage = create_autospec(FileStorage, instance=True)
    file_storage.delete.side_effect = [None, FileStorageUnavailableError]

    with pytest.raises(FileStorageUnavailableError):
        await create_sweeper(file_storage).delete_unneeded_files()

    assert await list_file_deletions(pool) == ["second"]

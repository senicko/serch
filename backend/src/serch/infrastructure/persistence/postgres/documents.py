from collections.abc import Sequence
from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import class_row, scalar_row

from serch.domain.projects.models import Document
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxRepo
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


class PostgresDocumentRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def start_upload(
        self, user_id: UUID, project_id: UUID, file_name: str, size_bytes: int, sha256: bytes
    ) -> Document | None:
        sql = """
        INSERT INTO documents (project_id, file_name, size_bytes, sha256, status)
        SELECT id, %s, %s, %s, 'uploading' FROM projects
        WHERE id = %s AND user_id = %s
        FOR KEY SHARE
        ON CONFLICT (project_id, sha256) DO UPDATE
        SET
            file_name = excluded.file_name,
            size_bytes = excluded.size_bytes,
            created_at = excluded.created_at
        WHERE documents.status = 'uploading'
        RETURNING id, project_id, file_name, size_bytes, status, error_code, created_at
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (file_name, size_bytes, sha256, project_id, user_id))

            return await cursor.fetchone()

    async def find_document(self, user_id: UUID, document_id: UUID) -> Document | None:
        sql = """
        SELECT
            documents.id,
            documents.project_id,
            documents.file_name,
            documents.size_bytes,
            documents.status,
            documents.error_code,
            documents.created_at
        FROM documents JOIN projects ON projects.id = documents.project_id
        WHERE documents.id = %s AND projects.user_id = %s
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (document_id, user_id))

            return await cursor.fetchone()

    async def find_document_by_hash(
        self, user_id: UUID, project_id: UUID, sha256: bytes
    ) -> Document | None:
        sql = """
        SELECT
            documents.id,
            documents.project_id,
            documents.file_name,
            documents.size_bytes,
            documents.status,
            documents.error_code,
            documents.created_at
        FROM documents JOIN projects ON projects.id = documents.project_id
        WHERE documents.project_id = %s AND documents.sha256 = %s AND projects.user_id = %s
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (project_id, sha256, user_id))

            return await cursor.fetchone()

    async def finish_upload(self, user_id: UUID, document_id: UUID) -> Document | None:
        sql = """
        UPDATE documents SET status = 'queued', enqueued_at = now()
        FROM projects
        WHERE projects.id = documents.project_id
            AND documents.id = %s
            AND documents.status = 'uploading'
            AND projects.user_id = %s
        RETURNING
            documents.id,
            documents.project_id,
            documents.file_name,
            documents.size_bytes,
            documents.status,
            documents.error_code,
            documents.created_at
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (document_id, user_id))

            return await cursor.fetchone()

    async def delete_document(self, user_id: UUID, document_id: UUID) -> bool:
        sql = """
        DELETE FROM documents USING projects
        WHERE projects.id = documents.project_id
            AND documents.id = %s
            AND projects.user_id = %s
        """

        cursor = await self._connection.execute(sql, (document_id, user_id))

        return cursor.rowcount == 1

    async def delete_abandoned_uploads(self, patience: timedelta) -> list[UUID]:
        sql = """
        DELETE FROM documents
        WHERE status = 'uploading' AND created_at <= now() - %s
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (patience,))

            return await cursor.fetchall()


class PostgresDocumentDeletionRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_deletion(self, document_id: UUID, delay: timedelta) -> None:
        sql = "INSERT INTO document_deletions (document_id, delete_after) VALUES (%s, now() + %s)"
        await self._connection.execute(sql, (document_id, delay))

    async def list_due_document_ids(self, limit: int) -> list[UUID]:
        sql = """
        SELECT document_id FROM document_deletions
        WHERE delete_after <= now()
        ORDER BY delete_after
        LIMIT %s
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (limit,))

            return await cursor.fetchall()

    async def remove_deletions(self, document_ids: Sequence[UUID]) -> None:
        sql = "DELETE FROM document_deletions WHERE document_id = ANY(%s)"
        await self._connection.execute(sql, (list(document_ids),))


class PostgresDocumentUnitOfWork(UnitOfWork):
    document_repo: PostgresDocumentRepo
    document_deletion_repo: PostgresDocumentDeletionRepo
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.document_repo = PostgresDocumentRepo(self.connection)
        self.document_deletion_repo = PostgresDocumentDeletionRepo(self.connection)
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self

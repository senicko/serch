from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import class_row, scalar_row

from serch.domain.ingestion.models import DocumentClaim
from serch.domain.projects.models import DocumentErrorCode
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxRepo
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


class PostgresIngestionRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def claim_document(self, document_id: UUID, lease: timedelta) -> DocumentClaim | None:
        sql = """
        UPDATE documents
        SET status = 'processing', attempt = attempt + 1, lease_expires_at = now() + %s
        WHERE id = %s AND status = 'queued'
        RETURNING id AS document_id, attempt
        """

        async with self._connection.cursor(row_factory=class_row(DocumentClaim)) as cursor:
            await cursor.execute(sql, (lease, document_id))

            return await cursor.fetchone()

    async def renew_lease(self, claim: DocumentClaim, lease: timedelta) -> bool:
        sql = """
        UPDATE documents SET lease_expires_at = now() + %s
        WHERE id = %s AND status = 'processing' AND attempt = %s
        """

        cursor = await self._connection.execute(sql, (lease, claim.document_id, claim.attempt))

        return cursor.rowcount == 1

    async def release_document(self, claim: DocumentClaim) -> bool:
        sql = """
        UPDATE documents SET status = 'queued', lease_expires_at = NULL, enqueued_at = now()
        WHERE id = %s AND status = 'processing' AND attempt = %s
        """

        cursor = await self._connection.execute(sql, (claim.document_id, claim.attempt))

        return cursor.rowcount == 1

    async def finish_ingestion(self, claim: DocumentClaim) -> bool:
        sql = """
        UPDATE documents SET status = 'searchable', lease_expires_at = NULL
        WHERE id = %s AND status = 'processing' AND attempt = %s
        """

        cursor = await self._connection.execute(sql, (claim.document_id, claim.attempt))

        return cursor.rowcount == 1

    async def fail_document(self, claim: DocumentClaim, error_code: DocumentErrorCode) -> bool:
        sql = """
        UPDATE documents SET status = 'failed', error_code = %s, lease_expires_at = NULL
        WHERE id = %s AND status = 'processing' AND attempt = %s
        """

        cursor = await self._connection.execute(sql, (error_code, claim.document_id, claim.attempt))

        return cursor.rowcount == 1

    async def fail_abandoned_documents(self, max_attempts: int) -> list[UUID]:
        sql = """
        UPDATE documents
        SET status = 'failed', error_code = 'too-many-attempts', lease_expires_at = NULL
        WHERE status = 'processing' AND lease_expires_at <= now() AND attempt >= %s
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (max_attempts,))

            return await cursor.fetchall()

    async def requeue_stalled_documents(self, patience: timedelta) -> list[UUID]:
        sql = """
        UPDATE documents SET status = 'queued', lease_expires_at = NULL, enqueued_at = now()
        WHERE (status = 'processing' AND lease_expires_at <= now())
            OR (status = 'queued' AND enqueued_at <= now() - %s)
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (patience,))

            return await cursor.fetchall()


class PostgresIngestionUnitOfWork(UnitOfWork):
    ingestion_repo: PostgresIngestionRepo
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.ingestion_repo = PostgresIngestionRepo(self.connection)
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self

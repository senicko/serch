from typing import Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import class_row

from serch.domain.projects.models import Document
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


class PostgresSearchableDocumentRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def list_searchable_documents(self, project_id: UUID) -> list[Document]:
        sql = """
        SELECT id, project_id, file_name, size_bytes, status, error_code, created_at
        FROM documents
        WHERE project_id = %s AND status IN ('searchable', 'complete')
        ORDER BY file_name, id
        """

        async with self._connection.cursor(row_factory=class_row(Document)) as cursor:
            await cursor.execute(sql, (project_id,))

            return await cursor.fetchall()


class PostgresKnowledgeUnitOfWork(UnitOfWork):
    document_repo: PostgresSearchableDocumentRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.document_repo = PostgresSearchableDocumentRepo(self.connection)
        return self

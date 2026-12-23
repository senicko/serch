from datetime import datetime
from uuid import UUID

from psycopg.rows import scalar_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import require_row


async def insert_document(
    pool: AsyncConnectionPool, project_id: str, file_name: str, created_at: datetime
) -> UUID:
    sql = """
    INSERT INTO documents (project_id, file_name, size_bytes, sha256, created_at)
    VALUES (%s, %s, 1024, sha256('content'), %s)
    RETURNING id
    """

    async with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        await cursor.execute(sql, (project_id, file_name, created_at))

        return require_row(await cursor.fetchone())


async def insert_message(
    pool: AsyncConnectionPool,
    chat_id: str,
    role: str,
    content: str,
    created_at: datetime,
    citations: tuple[str, ...] = (),
) -> UUID:
    sql = """
    INSERT INTO messages (chat_id, role, content, citations, created_at)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id
    """

    async with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        await cursor.execute(sql, (chat_id, role, content, Jsonb(list(citations)), created_at))

        return require_row(await cursor.fetchone())

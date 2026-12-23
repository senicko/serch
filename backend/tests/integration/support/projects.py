from datetime import datetime
from uuid import UUID

from psycopg.rows import scalar_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import require_row


def insert_document(
    pool: ConnectionPool, project_id: str, file_name: str, created_at: datetime
) -> UUID:
    with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        cursor.execute(
            """
            INSERT INTO documents (project_id, file_name, size_bytes, sha256, created_at)
            VALUES (%s, %s, 1024, sha256('content'), %s)
            RETURNING id
            """,
            (project_id, file_name, created_at),
        )

        return require_row(cursor.fetchone())


def insert_message(
    pool: ConnectionPool,
    chat_id: str,
    role: str,
    content: str,
    created_at: datetime,
    citations: tuple[str, ...] = (),
) -> UUID:
    with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        cursor.execute(
            """
            INSERT INTO messages (chat_id, role, content, citations, created_at)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
            """,
            (chat_id, role, content, Jsonb(list(citations)), created_at),
        )

        return require_row(cursor.fetchone())

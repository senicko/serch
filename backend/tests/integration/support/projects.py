from datetime import datetime
from uuid import UUID, uuid4

from psycopg.rows import scalar_row
from psycopg_pool import AsyncConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import require_row


async def insert_document(
    pool: AsyncConnectionPool,
    project_id: str,
    file_name: str,
    created_at: datetime,
    status: str = "queued",
) -> UUID:
    sql = """
    INSERT INTO documents (project_id, file_name, size_bytes, sha256, status, created_at)
    VALUES (%s, %s, 1024, sha256(%s), %s, %s)
    RETURNING id
    """

    async with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        await cursor.execute(sql, (project_id, file_name, file_name.encode(), status, created_at))

        return require_row(await cursor.fetchone())


async def insert_chat(pool: AsyncConnectionPool, project_id: UUID) -> UUID:
    """Insert a chat without questions and return its ID."""

    sql = "INSERT INTO chats (project_id, title) VALUES (%s, 'Baselines') RETURNING id"

    async with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        await cursor.execute(sql, (project_id,))

        return require_row(await cursor.fetchone())


async def insert_message(
    pool: AsyncConnectionPool,
    chat_id: str,
    role: str,
    content: str,
    created_at: datetime,
) -> UUID:
    """Insert a message with a completed run of its own, and return the ID of the message."""

    run_id = uuid4()

    run_sql = """
    INSERT INTO runs (id, chat_id, graph_thread_id, workflow, workflow_version, status, ended_at)
    VALUES (%s, %s, %s, 'single', 1, 'completed', now())
    """

    message_sql = """
    INSERT INTO messages (chat_id, run_id, role, content, created_at)
    VALUES (%s, %s, %s, %s, %s)
    RETURNING id
    """

    message = (chat_id, run_id, role, content, created_at)

    async with pool.connection() as conn, conn.cursor(row_factory=scalar_row) as cursor:
        await cursor.execute(run_sql, (run_id, chat_id, run_id))
        await cursor.execute(message_sql, message)

        return require_row(await cursor.fetchone())

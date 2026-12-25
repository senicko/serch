from datetime import timedelta
from typing import Any
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import require_row


async def read_run(pool: AsyncConnectionPool, run_id: UUID) -> dict[str, Any]:
    """Return every column of a stored run."""

    sql = "SELECT * FROM runs WHERE id = %s"

    async with pool.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(sql, (run_id,))
        return require_row(await cursor.fetchone())


async def read_messages(pool: AsyncConnectionPool, chat_id: UUID) -> list[tuple[str, str]]:
    """Return the role and content of each message in a chat, oldest first."""

    sql = "SELECT role, content FROM messages WHERE chat_id = %s ORDER BY created_at, id"

    async with pool.connection() as conn:
        return await (await conn.execute(sql, (chat_id,))).fetchall()


async def read_outbox(pool: AsyncConnectionPool) -> list[tuple[str, dict[str, Any]]]:
    """Return the job name and payload of each outbox message, oldest first."""

    sql = "SELECT job_name, payload FROM outbox_messages ORDER BY created_at, id"

    async with pool.connection() as conn:
        return await (await conn.execute(sql)).fetchall()


async def expire_lease(pool: AsyncConnectionPool, run_id: UUID) -> None:
    """Move the end of the lease into the past."""

    sql = "UPDATE runs SET lease_expires_at = now() - interval '1 second' WHERE id = %s"

    async with pool.connection() as conn:
        await conn.execute(sql, (run_id,))


async def set_citations(pool: AsyncConnectionPool, run_id: UUID, citations: list[str]) -> None:
    """Add citations to the answer of a run."""

    sql = "UPDATE messages SET citations = %s WHERE run_id = %s AND role = 'assistant'"

    async with pool.connection() as conn:
        await conn.execute(sql, (Jsonb(citations), run_id))


async def make_run_older(pool: AsyncConnectionPool, run_id: UUID, age: timedelta) -> None:
    """Move every stored time of a run into the past, as if the given time had gone by."""

    sql = """
    UPDATE runs
    SET
        created_at = created_at - %(age)s,
        enqueued_at = enqueued_at - %(age)s,
        lease_expires_at = lease_expires_at - %(age)s,
        ended_at = ended_at - %(age)s
    WHERE id = %(run_id)s
    """

    async with pool.connection() as conn:
        await conn.execute(
            sql,
            {
                "age": age,
                "run_id": run_id,
            },
        )

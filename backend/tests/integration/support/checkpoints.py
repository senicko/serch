from uuid import UUID

from psycopg_pool import AsyncConnectionPool


async def insert_checkpoint(pool: AsyncConnectionPool, graph_thread_id: UUID) -> None:
    """Insert one row for the graph thread into each checkpoint table."""

    checkpoint_sql = """
    INSERT INTO langgraph.checkpoints (thread_id, checkpoint_id, checkpoint) VALUES (%s, '1', '{}')
    """

    blob_sql = """
    INSERT INTO langgraph.checkpoint_blobs (thread_id, channel, version, type)
    VALUES (%s, 'messages', '1', 'empty')
    """

    write_sql = """
    INSERT INTO langgraph.checkpoint_writes (
        thread_id, checkpoint_id, task_id, idx, channel, blob
    )
    VALUES (%s, '1', '1', 0, 'messages', '')
    """

    async with pool.connection() as conn:
        for sql in (checkpoint_sql, blob_sql, write_sql):
            await conn.execute(sql, (str(graph_thread_id),))


async def read_checkpoint_threads(pool: AsyncConnectionPool) -> list[tuple[str, UUID]]:
    """Return each checkpoint table with the graph threads that still have rows in it."""

    sql = """
    SELECT 'checkpoints', thread_id::uuid FROM langgraph.checkpoints
    UNION ALL SELECT 'blobs', thread_id::uuid FROM langgraph.checkpoint_blobs
    UNION ALL SELECT 'writes', thread_id::uuid FROM langgraph.checkpoint_writes
    """

    async with pool.connection() as conn:
        return await (await conn.execute(sql)).fetchall()

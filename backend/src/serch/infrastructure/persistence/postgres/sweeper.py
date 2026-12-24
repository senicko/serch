from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import scalar_row

from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxRepo
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


class PostgresStalledRunRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def cancel_abandoned_runs(self) -> list[UUID]:
        sql = """
        UPDATE runs SET status = 'cancelled', lease_expires_at = NULL, ended_at = now()
        WHERE status = 'running'
            AND lease_expires_at <= now()
            AND cancel_requested_at IS NOT NULL
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql)

            return await cursor.fetchall()

    async def fail_abandoned_runs(self, max_attempts: int) -> list[UUID]:
        sql = """
        UPDATE runs
        SET
            status = 'failed',
            error_code = 'too-many-attempts',
            lease_expires_at = NULL,
            ended_at = now()
        WHERE status = 'running'
            AND lease_expires_at <= now()
            AND lease_expires_at > enqueued_at
            AND cancel_requested_at IS NULL
            AND attempt >= %s
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (max_attempts,))

            return await cursor.fetchall()

    async def mark_stalled_runs_enqueued(self, patience: timedelta) -> list[UUID]:
        sql = """
        UPDATE runs SET enqueued_at = now()
        WHERE (status = 'queued' AND enqueued_at <= now() - %(patience)s)
            OR (
                status = 'running'
                AND lease_expires_at <= now()
                AND (enqueued_at < lease_expires_at OR enqueued_at <= now() - %(patience)s)
            )
        RETURNING id
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, {"patience": patience})

            return await cursor.fetchall()


class PostgresCheckpointRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def delete_unneeded_checkpoints(self, retention: timedelta, limit: int) -> int:
        threads_sql = """
        SELECT DISTINCT thread_id FROM langgraph.checkpoints
        WHERE NOT EXISTS (
            SELECT 1 FROM runs
            WHERE runs.graph_thread_id = checkpoints.thread_id::uuid
                AND (runs.ended_at IS NULL OR runs.ended_at > now() - %s)
        )
        LIMIT %s
        """

        checkpoints_sql = "DELETE FROM langgraph.checkpoints WHERE thread_id = ANY(%s)"
        blobs_sql = "DELETE FROM langgraph.checkpoint_blobs WHERE thread_id = ANY(%s)"
        writes_sql = "DELETE FROM langgraph.checkpoint_writes WHERE thread_id = ANY(%s)"

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(threads_sql, (retention, limit))
            thread_ids = await cursor.fetchall()

            for sql in (checkpoints_sql, blobs_sql, writes_sql):
                await cursor.execute(sql, (thread_ids,))

        return len(thread_ids)


class PostgresSweeperUnitOfWork(UnitOfWork):
    stalled_run_repo: PostgresStalledRunRepo
    checkpoint_repo: PostgresCheckpointRepo
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.stalled_run_repo = PostgresStalledRunRepo(self.connection)
        self.checkpoint_repo = PostgresCheckpointRepo(self.connection)
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self

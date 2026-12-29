from collections.abc import Sequence
from datetime import timedelta
from typing import Literal, Self
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation
from psycopg.rows import class_row, dict_row, scalar_row
from psycopg.types.json import Jsonb

from serch.domain.projects.models import Message, MessageRole
from serch.domain.runs.errors import ChatHasActiveRunError, RunNotFoundError
from serch.domain.runs.models import Run, RunEnd, RunErrorCode, RunEvent, RunWithMessages, Workflow
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxRepo
from serch.infrastructure.persistence.postgres.projects import PostgresChatRepo
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


class PostgresRunRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def lock_chat(self, user_id: UUID, chat_id: UUID) -> bool:
        sql = """
        SELECT 1 FROM chats JOIN projects ON projects.id = chats.project_id
        WHERE chats.id = %s AND projects.user_id = %s
        FOR KEY SHARE OF chats
        """

        cursor = await self._connection.execute(sql, (chat_id, user_id))

        return await cursor.fetchone() is not None

    async def add_run(self, run_id: UUID, chat_id: UUID, workflow: Workflow) -> Run | None:
        sql = """
        INSERT INTO runs (id, chat_id, graph_thread_id, workflow, workflow_version)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING
        RETURNING
            id,
            chat_id,
            (SELECT project_id FROM chats WHERE chats.id = runs.chat_id) AS project_id,
            graph_thread_id,
            workflow,
            workflow_version,
            status,
            attempt
        """

        async with self._connection.cursor(row_factory=class_row(Run)) as cursor:
            try:
                await cursor.execute(
                    sql, (run_id, chat_id, run_id, workflow.name, workflow.version)
                )
            except UniqueViolation as error:
                if error.diag.constraint_name != "runs_active_chat_id_key":
                    raise

                raise ChatHasActiveRunError from error

            return await cursor.fetchone()

    async def find_run(self, user_id: UUID, run_id: UUID) -> Run | None:
        sql = """
        SELECT
            runs.id,
            runs.chat_id,
            chats.project_id,
            runs.graph_thread_id,
            runs.workflow,
            runs.workflow_version,
            runs.status,
            runs.attempt
        FROM runs
        JOIN chats ON chats.id = runs.chat_id
        JOIN projects ON projects.id = chats.project_id
        WHERE runs.id = %s AND projects.user_id = %s
        """

        async with self._connection.cursor(row_factory=class_row(Run)) as cursor:
            await cursor.execute(sql, (run_id, user_id))

            return await cursor.fetchone()

    async def list_runs(self, user_id: UUID, chat_id: UUID) -> list[RunWithMessages] | None:
        sql = """
        SELECT
            runs.id,
            runs.status,
            runs.error_code,
            runs.created_at,
            messages.id AS message_id,
            messages.role,
            messages.content,
            messages.citations
        FROM chats
        JOIN projects ON projects.id = chats.project_id
        LEFT JOIN runs ON runs.chat_id = chats.id
        LEFT JOIN messages ON messages.run_id = runs.id
        WHERE chats.id = %s AND projects.user_id = %s
        ORDER BY runs.created_at, runs.id, messages.created_at, messages.id
        """

        async with self._connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(sql, (chat_id, user_id))
            rows = await cursor.fetchall()

        if not rows:
            return None

        runs: list[RunWithMessages] = []

        if rows[0]["id"] is None:
            return runs

        for row in rows:
            if not runs or runs[-1].id != row["id"]:
                runs.append(
                    RunWithMessages(
                        row["id"], row["status"], row["error_code"], row["created_at"], messages=[]
                    )
                )

            runs[-1].messages.append(
                Message(row["message_id"], row["role"], row["content"], row["citations"])
            )

        return runs

    async def find_run_end(self, run_id: UUID) -> RunEnd | None:
        sql = "SELECT status, error_code, events FROM runs WHERE id = %s"

        cursor = await self._connection.execute(sql, (run_id,))
        row = await cursor.fetchone()
        if row is None:
            raise RunNotFoundError

        status, error_code, events = row
        if status in ("queued", "running"):
            return None

        return RunEnd(status, error_code, events)

    async def claim_run(self, run_id: UUID, lease: timedelta) -> Run | None:
        sql = """
        UPDATE runs
        SET status = 'running', attempt = attempt + 1, lease_expires_at = now() + %s
        WHERE id = %s AND status = 'queued'
        RETURNING
            id,
            chat_id,
            (SELECT project_id FROM chats WHERE chats.id = runs.chat_id) AS project_id,
            graph_thread_id,
            workflow,
            workflow_version,
            status,
            attempt
        """

        async with self._connection.cursor(row_factory=class_row(Run)) as cursor:
            await cursor.execute(sql, (lease, run_id))

            return await cursor.fetchone()

    async def renew_lease(self, run_id: UUID, attempt: int, lease: timedelta) -> bool | None:
        sql = """
        UPDATE runs SET lease_expires_at = now() + %s
        WHERE id = %s AND status = 'running' AND attempt = %s
        RETURNING cancel_requested_at IS NOT NULL
        """

        async with self._connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(sql, (lease, run_id, attempt))

            return await cursor.fetchone()

    async def cancel_run(self, user_id: UUID, run_id: UUID) -> bool:
        sql = """
        UPDATE runs
        SET
            cancel_requested_at = coalesce(runs.cancel_requested_at, now()),
            status = CASE runs.status WHEN 'queued' THEN 'cancelled' ELSE runs.status END,
            ended_at = CASE runs.status WHEN 'queued' THEN now() END
        FROM chats JOIN projects ON projects.id = chats.project_id
        WHERE chats.id = runs.chat_id
            AND runs.id = %s
            AND projects.user_id = %s
            AND runs.status IN ('queued', 'running')
        """

        cursor = await self._connection.execute(sql, (run_id, user_id))

        return cursor.rowcount == 1

    async def end_run(
        self,
        run_id: UUID,
        attempt: int,
        status: Literal["completed", "cancelled", "failed"],
        events: list[RunEvent],
        error_code: RunErrorCode | None = None,
    ) -> bool:
        sql = """
        UPDATE runs
        SET status = %s, events = %s, error_code = %s, lease_expires_at = NULL, ended_at = now()
        WHERE id = %s AND status = 'running' AND attempt = %s
        """

        cursor = await self._connection.execute(
            sql, (status, Jsonb(events), error_code, run_id, attempt)
        )

        return cursor.rowcount == 1

    async def release_run(self, run_id: UUID, attempt: int) -> bool:
        sql = """
        UPDATE runs SET status = 'queued', lease_expires_at = NULL, enqueued_at = now()
        WHERE id = %s AND status = 'running' AND attempt = %s
        """

        cursor = await self._connection.execute(sql, (run_id, attempt))

        return cursor.rowcount == 1

    async def list_messages(self, chat_id: UUID) -> list[Message]:
        sql = """
        SELECT id, role, content, citations FROM messages
        WHERE chat_id = %s
        ORDER BY created_at, id
        """

        async with self._connection.cursor(row_factory=class_row(Message)) as cursor:
            await cursor.execute(sql, (chat_id,))

            return await cursor.fetchall()

    async def add_message(
        self, run: Run, role: MessageRole, content: str, citations: Sequence[str] = ()
    ) -> None:
        sql = """
        INSERT INTO messages (chat_id, run_id, role, content, citations)
        VALUES (%s, %s, %s, %s, %s)
        """

        await self._connection.execute(
            sql, (run.chat_id, run.id, role, content, Jsonb(list(citations)))
        )


class PostgresRunUnitOfWork(UnitOfWork):
    chat_repo: PostgresChatRepo
    run_repo: PostgresRunRepo
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.chat_repo = PostgresChatRepo(self.connection)
        self.run_repo = PostgresRunRepo(self.connection)
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self

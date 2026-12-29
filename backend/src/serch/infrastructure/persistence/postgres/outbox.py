import asyncio
import logging
from collections.abc import Sequence
from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import AsyncConnection, OperationalError
from psycopg.types.json import Jsonb

from serch.application.outbox.ports import (
    ChatTitleJob,
    IngestionJob,
    Job,
    OutboxMessage,
    RunJob,
)
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork

RECONNECT_DELAY = timedelta(seconds=1)

RUN_JOB_NAME = "run"
CHAT_TITLE_JOB_NAME = "chat-title"
INGESTION_JOB_NAME = "ingestion"

logger = logging.getLogger(__name__)


class PostgresOutboxRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_message(self, job: Job) -> None:
        sql = "INSERT INTO outbox_messages (job_name, payload) VALUES (%s, %s)"

        match job:
            case RunJob(run_id):
                message = (RUN_JOB_NAME, Jsonb({"run_id": str(run_id)}))
            case ChatTitleJob(chat_id):
                message = (CHAT_TITLE_JOB_NAME, Jsonb({"chat_id": str(chat_id)}))
            case IngestionJob(document_id):
                message = (INGESTION_JOB_NAME, Jsonb({"document_id": str(document_id)}))

        await self._connection.execute(sql, message)

        notify_sql = "NOTIFY outbox_messages"
        await self._connection.execute(notify_sql)

    async def claim_messages(self, limit: int, duration: timedelta) -> list[OutboxMessage]:
        sql = """
        WITH claimable AS (
            SELECT id FROM outbox_messages
            WHERE job_name = ANY(%s) AND (claimed_until IS NULL OR claimed_until <= now())
            ORDER BY created_at, id
            LIMIT %s
            FOR UPDATE SKIP LOCKED
        )
        UPDATE outbox_messages SET claimed_until = now() + %s
        FROM claimable
        WHERE outbox_messages.id = claimable.id
        RETURNING outbox_messages.id, outbox_messages.job_name, outbox_messages.payload
        """

        job_names = [RUN_JOB_NAME, CHAT_TITLE_JOB_NAME, INGESTION_JOB_NAME]
        cursor = await self._connection.execute(sql, (job_names, limit, duration))

        return [
            OutboxMessage(message_id, parse_job(job_name, payload))
            async for message_id, job_name, payload in cursor
        ]

    async def delete_messages(self, message_ids: Sequence[UUID]) -> None:
        sql = "DELETE FROM outbox_messages WHERE id = ANY(%s)"
        await self._connection.execute(sql, (list(message_ids),))


def parse_job(job_name: str, payload: dict[str, str]) -> Job:
    """
    Return the job that a message describes.

    Raises:
        ValueError: The kind of job is unknown.
    """

    match job_name:
        case "run":
            return RunJob(UUID(payload["run_id"]))
        case "chat-title":
            return ChatTitleJob(UUID(payload["chat_id"]))
        case "ingestion":
            return IngestionJob(UUID(payload["document_id"]))
        case _:
            raise ValueError(job_name)


class PostgresOutboxUnitOfWork(UnitOfWork):
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self


async def listen_for_outbox_messages(database_url: str, message_added: asyncio.Event) -> None:
    """Set the event whenever messages may have been added to the outbox, until cancelled."""

    sql = "LISTEN outbox_messages"

    while True:
        try:
            async with await AsyncConnection.connect(database_url, autocommit=True) as connection:
                await connection.execute(sql)
                message_added.set()

                async for _ in connection.notifies():
                    message_added.set()
        except OperationalError as error:
            logger.warning("Not listening for outbox messages, connecting again: %s", error)

        await asyncio.sleep(RECONNECT_DELAY.total_seconds())

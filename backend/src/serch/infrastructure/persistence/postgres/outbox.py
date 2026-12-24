import asyncio
import logging
from collections.abc import Sequence
from datetime import timedelta
from typing import Self
from uuid import UUID

from psycopg import AsyncConnection, OperationalError
from psycopg.types.json import Jsonb

from serch.application.outbox.ports import OutboxMessage, ResearchJob
from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork

RECONNECT_DELAY = timedelta(seconds=1)

logger = logging.getLogger(__name__)


class PostgresOutboxRepo:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add_message(self, job: ResearchJob) -> None:
        sql = "INSERT INTO outbox_messages (job_name, payload) VALUES ('research', %s)"
        await self._connection.execute(sql, (Jsonb({"run_id": str(job.run_id)}),))

        notify_sql = "NOTIFY outbox_messages"
        await self._connection.execute(notify_sql)

    async def claim_messages(self, limit: int, duration: timedelta) -> list[OutboxMessage]:
        sql = """
        WITH claimable AS (
            SELECT id FROM outbox_messages
            WHERE job_name = 'research' AND (claimed_until IS NULL OR claimed_until <= now())
            ORDER BY created_at, id
            LIMIT %s
            FOR UPDATE SKIP LOCKED
        )
        UPDATE outbox_messages SET claimed_until = now() + %s
        FROM claimable
        WHERE outbox_messages.id = claimable.id
        RETURNING outbox_messages.id, outbox_messages.payload ->> 'run_id'
        """

        cursor = await self._connection.execute(sql, (limit, duration))

        return [
            OutboxMessage(message_id, ResearchJob(run_id=UUID(run_id)))
            async for message_id, run_id in cursor
        ]

    async def delete_messages(self, message_ids: Sequence[UUID]) -> None:
        sql = "DELETE FROM outbox_messages WHERE id = ANY(%s)"
        await self._connection.execute(sql, (list(message_ids),))


class PostgresOutboxUnitOfWork(UnitOfWork):
    outbox_repo: PostgresOutboxRepo

    async def __aenter__(self) -> Self:
        await super().__aenter__()
        self.outbox_repo = PostgresOutboxRepo(self.connection)
        return self


async def listen_for_outbox_messages(database_url: str, message_added: asyncio.Event) -> None:
    """
    Set the event whenever a message is added to the outbox. Runs until it is cancelled.

    Uses a connection of its own and opens a new one when it is lost. The event is also set after
    connecting, because messages may have been added before.
    """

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

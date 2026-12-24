import asyncio
from collections.abc import Sequence
from uuid import UUID

from dramatiq.brokers.redis import RedisBroker
from psycopg_pool import AsyncConnectionPool

from serch.application.outbox.ports import ResearchJob
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxUnitOfWork


async def add_jobs_to_outbox(pool: AsyncConnectionPool, run_ids: Sequence[UUID]) -> None:
    async with PostgresOutboxUnitOfWork(pool) as uow:
        for run_id in run_ids:
            await uow.outbox_repo.add_message(ResearchJob(run_id))

        await uow.commit()


async def expire_claims(pool: AsyncConnectionPool) -> None:
    """Move the end of every claim on an outbox message into the past."""

    sql = """
    UPDATE outbox_messages SET claimed_until = now() - interval '1 second'
    WHERE claimed_until IS NOT NULL
    """

    async with pool.connection() as conn:
        await conn.execute(sql)


async def take_queued_jobs(broker: RedisBroker) -> list[UUID]:
    """Remove all jobs from the queue. Return the run ID of each."""

    def take_all() -> list[UUID]:
        consumer = broker.consume("runs", prefetch=1000, timeout=10)
        run_ids = []

        while (message := next(consumer)) is not None:
            run_ids.append(UUID(message.args[0]))
            consumer.ack(message)

        return run_ids

    return await asyncio.to_thread(take_all)

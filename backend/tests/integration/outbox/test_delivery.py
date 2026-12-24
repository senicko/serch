import asyncio
import signal
import sys
from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from dramatiq.brokers.redis import RedisBroker
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from serch.application.outbox.ports import JobQueue
from serch.application.outbox.service import OutboxService
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxUnitOfWork
from serch.infrastructure.queue.dramatiq import DramatiqJobQueue
from tests.integration.support.connections import open_connections
from tests.integration.support.outbox import (
    add_jobs_to_outbox,
    expire_claims,
    take_queued_jobs,
)
from tests.integration.support.runs import read_outbox


@pytest.fixture
def outbox_service(pool: AsyncConnectionPool, broker: RedisBroker) -> OutboxService:
    return OutboxService(lambda: PostgresOutboxUnitOfWork(pool), DramatiqJobQueue(broker))


async def test_several_relays_at_once_deliver_each_job_once(
    outbox_service: OutboxService, pool: AsyncConnectionPool, broker: RedisBroker
) -> None:
    run_ids = [uuid4() for _ in range(250)]
    await add_jobs_to_outbox(pool, run_ids)
    await open_connections(pool, 4)

    async def run_relay() -> None:
        while await outbox_service.deliver_messages():
            pass

    await asyncio.gather(*[run_relay() for _ in range(4)])

    assert sorted(await take_queued_jobs(broker)) == sorted(run_ids)
    assert await read_outbox(pool) == []


async def test_relay_killed_before_deleting_a_message_delivers_its_job_twice(
    outbox_service: OutboxService, pool: AsyncConnectionPool, broker: RedisBroker
) -> None:
    run_id = uuid4()
    await add_jobs_to_outbox(pool, [run_id])

    relay = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "tests.integration.support.killed_relay"
    )

    assert await asyncio.wait_for(relay.wait(), timeout=10) == -signal.SIGKILL
    assert await outbox_service.deliver_messages() == 0

    await expire_claims(pool)

    assert await outbox_service.deliver_messages() == 1
    assert await take_queued_jobs(broker) == [run_id, run_id]
    assert await read_outbox(pool) == []


async def test_only_messages_that_reached_the_queue_are_deleted(pool: AsyncConnectionPool) -> None:
    await add_jobs_to_outbox(pool, [uuid4(), uuid4(), uuid4()])
    job_queue = create_autospec(JobQueue, instance=True)
    job_queue.enqueue.side_effect = [None, ConnectionError]

    with pytest.raises(ConnectionError):
        await OutboxService(lambda: PostgresOutboxUnitOfWork(pool), job_queue).deliver_messages()

    assert len(await read_outbox(pool)) == 2


async def test_unknown_job_does_not_hold_up_the_others(
    outbox_service: OutboxService, pool: AsyncConnectionPool, broker: RedisBroker
) -> None:
    sql = "INSERT INTO outbox_messages (job_name, payload) VALUES ('from-a-newer-version', %s)"
    run_id = uuid4()

    async with pool.connection() as conn:
        await conn.execute(sql, (Jsonb({}),))

    await add_jobs_to_outbox(pool, [run_id])
    await outbox_service.deliver_messages()

    assert await take_queued_jobs(broker) == [run_id]
    assert await read_outbox(pool) == [("from-a-newer-version", {})]

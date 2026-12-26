import asyncio
import signal
import sys
from uuid import uuid4

from dramatiq.brokers.redis import RedisBroker
from psycopg_pool import AsyncConnectionPool

from serch.dependencies import load_settings
from serch.infrastructure.persistence.postgres.outbox import listen_for_outbox_messages
from tests.integration.support.outbox import add_jobs_to_outbox, take_queued_jobs
from tests.integration.support.waiting import wait_until


async def test_new_message_wakes_the_relay_and_sigterm_ends_it(
    pool: AsyncConnectionPool, broker: RedisBroker
) -> None:
    first_id, second_id = uuid4(), uuid4()
    await add_jobs_to_outbox(pool, [first_id])

    relay = await asyncio.create_subprocess_exec(sys.executable, "-m", "serch.cmd.relay")

    try:
        assert await wait_until(lambda: take_queued_jobs(broker)) == [first_id]

        await add_jobs_to_outbox(pool, [second_id])
        assert await wait_until(lambda: take_queued_jobs(broker), timeout=2) == [second_id]

        relay.send_signal(signal.SIGTERM)
        assert await asyncio.wait_for(relay.wait(), timeout=5) == 0
    finally:
        if relay.returncode is None:
            relay.kill()
            await relay.wait()


async def test_relay_listens_again_after_its_connection_is_lost(pool: AsyncConnectionPool) -> None:
    sql = """
    SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity
    WHERE datname = current_database() AND query = 'LISTEN outbox_messages'
    """

    message_added = asyncio.Event()

    listener = asyncio.create_task(
        listen_for_outbox_messages(load_settings().database_url, message_added)
    )

    try:
        async with asyncio.timeout(5):
            await message_added.wait()
            message_added.clear()

            async with pool.connection() as conn:
                assert await (await conn.execute(sql)).fetchone() == (1,)

            await message_added.wait()
            message_added.clear()

            await add_jobs_to_outbox(pool, [uuid4()])
            await message_added.wait()
    finally:
        listener.cancel()

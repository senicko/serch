import asyncio
from contextlib import AsyncExitStack

from psycopg_pool import AsyncConnectionPool


async def open_connections(pool: AsyncConnectionPool, count: int) -> None:
    """Fill the pool, so that work started together runs in parallel and does not queue."""

    async with AsyncExitStack() as stack:
        for _ in range(count):
            await stack.enter_async_context(pool.connection())


async def wait_until_blocked_by(pool: AsyncConnectionPool, backend_pid: int) -> None:
    """Wait until another connection needs a lock that `backend_pid` holds."""

    sql = "SELECT 1 FROM pg_stat_activity WHERE %s = ANY (pg_blocking_pids(pid))"

    async with asyncio.timeout(5), pool.connection() as conn:
        while await (await conn.execute(sql, (backend_pid,))).fetchone() is None:
            await conn.rollback()
            await asyncio.sleep(0.01)

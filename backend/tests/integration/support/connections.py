from contextlib import AsyncExitStack

from psycopg_pool import AsyncConnectionPool


async def open_connections(pool: AsyncConnectionPool, count: int) -> None:
    """Fill the pool, so that work started together runs in parallel and does not queue."""

    async with AsyncExitStack() as stack:
        for _ in range(count):
            await stack.enter_async_context(pool.connection())

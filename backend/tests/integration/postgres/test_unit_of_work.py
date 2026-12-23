import asyncio

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


async def add_user(uow: UnitOfWork) -> None:
    sql = "INSERT INTO users (email) VALUES ('ada@example.com')"
    await uow.connection.execute(sql)


async def count_users(pool: AsyncConnectionPool) -> int:
    sql = "SELECT id FROM users"

    async with pool.connection() as conn:
        cursor = await conn.execute(sql)
        return len(await cursor.fetchall())


async def test_uncommitted_work_is_rolled_back(pool: AsyncConnectionPool) -> None:
    async with UnitOfWork(pool) as uow:
        await add_user(uow)

    assert await count_users(pool) == 0


async def test_connections_return_to_the_pool(pool: AsyncConnectionPool) -> None:
    for _ in range(pool.max_size + 1):
        async with UnitOfWork(pool):
            pass


async def test_cancelled_work_is_rolled_back_and_returns_its_connection(
    pool: AsyncConnectionPool,
) -> None:
    sql = "SELECT pg_sleep(60)"

    for _ in range(pool.max_size + 1):
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.05), UnitOfWork(pool) as uow:
                await add_user(uow)
                await uow.connection.execute(sql)

    assert await count_users(pool) == 0


async def test_lost_connection_does_not_hide_the_original_error(pool: AsyncConnectionPool) -> None:
    with pytest.raises(ValueError, match="boom"):
        async with UnitOfWork(pool) as uow:
            await uow.connection.close()
            raise ValueError("boom")

    assert await count_users(pool) == 0

from psycopg_pool import AsyncConnectionPool


async def check_database(pool: AsyncConnectionPool) -> None:
    """
    Run a query against the database.

    Raises:
        PoolTimeout: No connection is available within two seconds.
    """

    sql = "SELECT 1"

    async with pool.connection(timeout=2) as connection:
        await connection.execute(sql)

from psycopg_pool import ConnectionPool


def check_database(pool: ConnectionPool) -> None:
    """
    Run a query against the database.

    Raises:
        PoolTimeout: No connection is available within two seconds.
    """

    sql = "SELECT 1"

    with pool.connection(timeout=2) as connection:
        connection.execute(sql)

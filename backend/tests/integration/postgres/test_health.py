import pytest
from psycopg_pool import ConnectionPool, PoolClosed

from serch.infrastructure.persistence.postgres.health import check_database


def test_check_passes_when_the_database_answers(pool: ConnectionPool) -> None:
    check_database(pool)


def test_check_fails_without_a_connection(pool: ConnectionPool) -> None:
    closed = ConnectionPool(pool.conninfo, open=False)

    with pytest.raises(PoolClosed):
        check_database(closed)

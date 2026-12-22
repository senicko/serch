import pytest
from psycopg_pool import ConnectionPool

from serch.infrastructure.persistence.postgres.unit_of_work import UnitOfWork


def add_user(uow: UnitOfWork) -> None:
    uow.connection.execute("INSERT INTO users (email) VALUES ('ada@example.com')")


def count_users(pool: ConnectionPool) -> int:
    with pool.connection() as conn:
        return len(conn.execute("SELECT id FROM users").fetchall())


def test_committed_work_is_saved(pool: ConnectionPool) -> None:
    with UnitOfWork(pool) as uow:
        add_user(uow)
        uow.commit()

    assert count_users(pool) == 1


def test_uncommitted_work_is_rolled_back(pool: ConnectionPool) -> None:
    with UnitOfWork(pool) as uow:
        add_user(uow)

    assert count_users(pool) == 0


def test_error_rolls_back_and_is_not_hidden(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="boom"), UnitOfWork(pool) as uow:
        add_user(uow)
        raise ValueError("boom")

    assert count_users(pool) == 0


def test_connections_return_to_the_pool(pool: ConnectionPool) -> None:
    for _ in range(pool.max_size + 1):
        with UnitOfWork(pool):
            pass


def test_lost_connection_does_not_hide_the_original_error(pool: ConnectionPool) -> None:
    with pytest.raises(ValueError, match="boom"), UnitOfWork(pool) as uow:
        uow.connection.close()
        raise ValueError("boom")

    assert count_users(pool) == 0

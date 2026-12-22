"""Database transactions."""

from types import TracebackType
from typing import Self

from psycopg import Connection
from psycopg_pool import ConnectionPool


class UnitOfWork:
    """A database transaction, used as a context manager.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    Subclasses create their repositories in `__enter__`. Instances must not be shared between
    threads or nested.
    """

    connection: Connection

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def __enter__(self) -> Self:
        self.connection = self._pool.getconn()

        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if not self.connection.closed:
                self.connection.rollback()
        finally:
            self._pool.putconn(self.connection)

    def commit(self) -> None:
        """Save all changes made since the block started or since the last commit."""

        self.connection.commit()


def require_row[T](row: T | None) -> T:
    """Return the row of a query that always produces one.

    Raises:
        RuntimeError: The query returned no row.
    """

    if row is None:
        raise RuntimeError("Expected a row, but the query returned none")

    return row

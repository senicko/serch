from types import TracebackType
from typing import Self

from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool


class UnitOfWork:
    """
    A database transaction, used as an async context manager.

    Changes are saved only by `commit`. Leaving the block rolls back everything else.
    Subclasses create their repositories in `__aenter__`. Instances must not be shared between
    asyncio tasks or nested.
    """

    connection: AsyncConnection

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def __aenter__(self) -> Self:
        self.connection = await self._pool.getconn()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if not self.connection.closed:
                await self.connection.rollback()
        finally:
            await self._pool.putconn(self.connection)

    async def commit(self) -> None:
        """Save all changes made since the block started or since the last commit."""
        await self.connection.commit()


def require_row[T](row: T | None) -> T:
    """Return the row of a query that always produces one.

    Raises:
        RuntimeError: The query returned no row.
    """

    if row is None:
        raise RuntimeError("Expected a row, but the query returned none")

    return row

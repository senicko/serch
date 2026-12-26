from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool


@asynccontextmanager
async def open_checkpointer(
    database_url: str, max_pool_size: int
) -> AsyncGenerator[AsyncPostgresSaver]:
    """
    Keep a connection pool open for LangGraph, which saves the progress of graph threads with it.

    The connections have the settings that `AsyncPostgresSaver` requires, and use the tables in the
    `langgraph` schema.
    """

    async with AsyncConnectionPool(
        database_url,
        connection_class=AsyncConnection[DictRow],
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
            "options": "-c search_path=langgraph",
        },
        min_size=1,
        max_size=max_pool_size,
        open=False,
        check=AsyncConnectionPool[AsyncConnection[DictRow]].check_connection,
    ) as pool:
        yield AsyncPostgresSaver(pool)

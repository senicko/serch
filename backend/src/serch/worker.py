import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import dramatiq
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from serch.agents.executor import RunExecutor
from serch.application.runs.service import RunService
from serch.config import ModelSettings, Settings
from serch.infrastructure.llm.openrouter import create_chat_model
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.persistence.redis.event_log import (
    RedisEventLog,
    create_event_log_client,
)
from serch.infrastructure.queue.dramatiq import create_broker, serve_research_jobs

settings = Settings()
model_settings = ModelSettings()


@asynccontextmanager
async def open_run_executor() -> AsyncGenerator[RunExecutor]:
    """Keep the connections of a worker open, and connect the classes that work on runs."""

    checkpoint_connection: dict[str, Any] = {
        "autocommit": True,
        "prepare_threshold": 0,
        "row_factory": dict_row,
        "options": "-c search_path=langgraph",
    }

    async with (
        AsyncConnectionPool(
            settings.database_url,
            min_size=1,
            max_size=10,
            open=False,
            check=AsyncConnectionPool.check_connection,
        ) as pool,
        AsyncConnectionPool(
            settings.database_url,
            connection_class=AsyncConnection[DictRow],
            kwargs=checkpoint_connection,
            min_size=1,
            max_size=4,
            open=False,
            check=AsyncConnectionPool[AsyncConnection[DictRow]].check_connection,
        ) as checkpoint_pool,
        create_event_log_client(settings.redis_url) as event_log_client,
    ):
        yield RunExecutor(
            run_service=RunService(lambda: PostgresRunUnitOfWork(pool)),
            event_log=RedisEventLog(event_log_client),
            model=create_chat_model(model_settings.openrouter_api_key, model_settings.model_chat),
            checkpointer=AsyncPostgresSaver(checkpoint_pool),
        )


logging.getLogger("psycopg.pool").setLevel(logging.WARNING)

broker = create_broker(settings.redis_url)
serve_research_jobs(broker, open_run_executor)
dramatiq.set_broker(broker)

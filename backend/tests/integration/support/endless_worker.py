"""A Dramatiq worker whose runs never end and are handed over when it is stopped."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from unittest.mock import create_autospec
from uuid import UUID

import dramatiq
from psycopg_pool import AsyncConnectionPool

from serch.agents.chat_titles import ChatTitleWriter
from serch.application.runs.service import RunService
from serch.config import Settings
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.queue.dramatiq import (
    ChatJobExecutors,
    create_redis_broker,
    serve_chat_jobs,
)

settings = Settings()


@dataclass(frozen=True)
class EndlessRunExecutor:
    run_service: RunService

    async def execute_run(self, run_id: UUID) -> None:
        run = await self.run_service.claim_run(run_id)
        if run is None:
            return

        try:
            await asyncio.Event().wait()
        finally:
            await self.run_service.release_run(run)


@asynccontextmanager
async def open_executors() -> AsyncGenerator[ChatJobExecutors]:
    async with AsyncConnectionPool(settings.database_url, open=False) as pool:
        yield ChatJobExecutors(
            run_executor=EndlessRunExecutor(RunService(lambda: PostgresRunUnitOfWork(pool))),
            chat_title_writer=create_autospec(ChatTitleWriter, instance=True),
        )


broker = create_redis_broker(settings.redis_url)
serve_chat_jobs(broker, open_executors)
dramatiq.set_broker(broker)

"""A Dramatiq worker whose runs never end. It hands them over when it is stopped."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

import dramatiq
from psycopg_pool import AsyncConnectionPool

from serch.application.runs.service import RunService
from serch.config import Settings
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.queue.dramatiq import create_redis_broker, serve_run_jobs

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
async def open_executor() -> AsyncGenerator[EndlessRunExecutor]:
    async with AsyncConnectionPool(settings.database_url, open=False) as pool:
        yield EndlessRunExecutor(RunService(lambda: PostgresRunUnitOfWork(pool)))


broker = create_redis_broker(settings.redis_url)
serve_run_jobs(broker, open_executor)
dramatiq.set_broker(broker)

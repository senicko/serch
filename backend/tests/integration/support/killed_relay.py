"""A relay process that is killed after it adds its first job to the queue."""

import asyncio
import os
import signal

from psycopg_pool import AsyncConnectionPool

from serch.application.outbox.ports import RunJob
from serch.application.outbox.service import OutboxService
from serch.config import Settings
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxUnitOfWork
from serch.infrastructure.queue.dramatiq import DramatiqJobQueue, create_redis_broker


class KillingJobQueue(DramatiqJobQueue):
    async def enqueue(self, job: RunJob) -> None:
        await super().enqueue(job)
        os.kill(os.getpid(), signal.SIGKILL)


async def main() -> None:
    settings = Settings()

    async with AsyncConnectionPool(settings.database_url, open=False) as pool:
        job_queue = KillingJobQueue(create_redis_broker(settings.redis_url))
        await OutboxService(lambda: PostgresOutboxUnitOfWork(pool), job_queue).deliver_messages()


if __name__ == "__main__":
    asyncio.run(main())

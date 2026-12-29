import asyncio
import logging
import os
import signal
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from unittest.mock import create_autospec
from uuid import UUID, uuid4

import pytest
from dramatiq import Worker
from dramatiq.brokers.redis import RedisBroker
from psycopg_pool import AsyncConnectionPool

from serch.agents.chat_titles import ChatTitleWriter
from serch.application.outbox.ports import RunJob
from serch.application.outbox.service import OutboxService
from serch.application.runs.service import RunService
from serch.domain.runs.models import Workflow
from serch.infrastructure.persistence.postgres.outbox import PostgresOutboxUnitOfWork
from serch.infrastructure.queue.dramatiq import (
    ChatJobExecutors,
    DramatiqJobQueue,
    serve_chat_jobs,
)
from tests.integration.support.outbox import take_queued_jobs
from tests.integration.support.runs import read_run
from tests.integration.support.waiting import wait_until


async def test_stopped_worker_leaves_its_run_to_another_worker(
    run_service: RunService,
    pool: AsyncConnectionPool,
    broker: RedisBroker,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    outbox_service = OutboxService(lambda: PostgresOutboxUnitOfWork(pool), DramatiqJobQueue(broker))
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", Workflow("single", 1))
    await outbox_service.deliver_messages()

    async def is_run_claimed() -> bool:
        return (await read_run(pool, run.id))["status"] == "running"

    worker = await asyncio.create_subprocess_exec(
        "dramatiq",
        "tests.integration.support.endless_worker",
        "--processes",
        "1",
        start_new_session=True,
    )

    try:
        await wait_until(is_run_claimed)
        worker.send_signal(signal.SIGTERM)

        await wait_until(outbox_service.deliver_messages)
        assert await asyncio.wait_for(worker.wait(), timeout=10) == 0
    finally:
        if worker.returncode is None:
            os.killpg(worker.pid, signal.SIGKILL)
            await worker.wait()

    assert await take_queued_jobs(broker) == [run.id]
    assert (await read_run(pool, run.id))["attempt"] == 1
    assert await run_service.claim_run(run.id) is not None


async def test_crashed_run_is_logged_with_its_id_but_without_its_content(
    broker: RedisBroker, caplog: pytest.LogCaptureFixture
) -> None:
    content = "What Ada asked"
    run_id = uuid4()

    class CrashingRunExecutor:
        async def execute_run(self, run_id: UUID) -> None:
            raise ValueError(content)

    @asynccontextmanager
    async def open_executors() -> AsyncGenerator[ChatJobExecutors]:
        yield ChatJobExecutors(
            run_executor=CrashingRunExecutor(),
            chat_title_writer=create_autospec(ChatTitleWriter, instance=True),
        )

    def work_until_queue_is_empty() -> None:
        worker = Worker(broker, worker_threads=1, worker_timeout=50)
        worker.start()
        broker.join("runs", timeout=5000)
        worker.stop()

    serve_chat_jobs(broker, open_executors)
    await DramatiqJobQueue(broker).enqueue(RunJob(run_id))
    await asyncio.to_thread(work_until_queue_is_empty)

    errors = [record.message for record in caplog.records if record.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert str(run_id) in errors[0]
    assert content not in caplog.text

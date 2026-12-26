import asyncio
from uuid import UUID, uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.application.runs.service import RUN_LEASE, RunService
from serch.domain.projects.errors import ChatNotFoundError
from serch.domain.runs.models import Workflow
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from tests.integration.support.connections import open_connections, wait_until_blocked_by
from tests.integration.support.runs import read_messages, read_outbox, read_run

SINGLE = Workflow("single", 1)


async def test_question_sent_twice_at_once_starts_one_run(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run_id = uuid4()

    async with PostgresRunUnitOfWork(pool) as uow:
        run = await uow.run_repo.add_run(run_id, chat_id, SINGLE)
        assert run is not None
        await uow.run_repo.add_message(run, "user", "Why?")
        second = asyncio.create_task(run_service.start_run(ada_id, chat_id, run_id, "Why?", SINGLE))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    assert await asyncio.wait_for(second, timeout=5) == run
    assert await read_messages(pool, chat_id) == [("user", "Why?")]
    assert await read_outbox(pool) == []


async def test_run_cannot_start_in_a_chat_that_is_being_deleted(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    async with PostgresProjectUnitOfWork(pool) as uow:
        assert await uow.chat_repo.delete_chat(ada_id, chat_id)
        run = asyncio.create_task(run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

        with pytest.raises(ChatNotFoundError):
            await asyncio.wait_for(run, timeout=5)


async def test_only_one_of_many_workers_gets_a_run(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    await open_connections(pool, 10)

    claims = await asyncio.gather(*[run_service.claim_run(run.id) for _ in range(10)])

    assert len([claim for claim in claims if claim is not None]) == 1


async def test_cancelling_a_run_while_it_is_claimed_reaches_the_worker(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    queued = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)

    async with PostgresRunUnitOfWork(pool) as uow:
        run = await uow.run_repo.claim_run(queued.id, RUN_LEASE)
        assert run is not None
        cancellation = asyncio.create_task(run_service.cancel_run(ada_id, run.id))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    await asyncio.wait_for(cancellation, timeout=5)

    assert (await read_run(pool, run.id))["status"] == "running"
    assert await run_service.renew_lease(run) is True


async def test_cancelling_a_run_while_its_answer_is_saved_keeps_the_answer(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    queued = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    run = await run_service.claim_run(queued.id)
    assert run is not None

    async with PostgresRunUnitOfWork(pool) as uow:
        assert await uow.run_repo.end_run(run.id, run.attempt, "completed", [])
        await uow.run_repo.add_message(run, "assistant", "Because.")
        cancellation = asyncio.create_task(run_service.cancel_run(ada_id, run.id))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    await asyncio.wait_for(cancellation, timeout=5)

    assert (await read_run(pool, run.id))["status"] == "completed"
    assert await read_messages(pool, chat_id) == [("user", "Why?"), ("assistant", "Because.")]

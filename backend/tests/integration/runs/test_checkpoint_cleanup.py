from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.application.runs.sweeper import RunSweeperService
from serch.domain.runs.models import Run, Workflow
from serch.infrastructure.persistence.postgres.sweeper import PostgresSweeperUnitOfWork
from tests.integration.support.checkpoints import insert_checkpoint, read_checkpoint_threads
from tests.integration.support.runs import make_run_older

SINGLE = Workflow("single", 1)


@pytest.fixture
def run_sweeper_service(pool: AsyncConnectionPool) -> RunSweeperService:
    return RunSweeperService(lambda: PostgresSweeperUnitOfWork(pool))


@pytest.fixture
async def run(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> Run:
    """A claimed run whose graph thread has checkpoints."""

    started = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    run = await run_service.claim_run(started.id)
    assert run is not None
    await insert_checkpoint(pool, run.graph_thread_id)

    return run


async def is_cleaned_up(run_sweeper_service: RunSweeperService, pool: AsyncConnectionPool) -> bool:
    """
    Clean up once and check that either all checkpoints or none were deleted.

    Returns:
        Whether all checkpoints are gone.
    """

    await run_sweeper_service.delete_unneeded_checkpoints()
    count = len(await read_checkpoint_threads(pool))
    assert count in (0, 3)
    return count == 0


async def test_checkpoints_are_deleted_seven_days_after_the_run_ended(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    run: Run,
) -> None:
    await run_service.complete_run(run, "Because.", [], [])

    await make_run_older(pool, run.id, timedelta(days=6, hours=23))
    assert not await is_cleaned_up(run_sweeper_service, pool)

    await make_run_older(pool, run.id, timedelta(hours=2))
    assert await is_cleaned_up(run_sweeper_service, pool)


async def test_checkpoints_are_kept_while_a_later_run_needs_them(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    run: Run,
) -> None:
    sql = """
    INSERT INTO runs (id, chat_id, graph_thread_id, workflow, workflow_version)
    VALUES (%s, %s, %s, 'single', 1)
    """

    await run_service.complete_run(run, "Because.", [], [])
    await make_run_older(pool, run.id, timedelta(days=8))

    async with pool.connection() as conn:
        await conn.execute(sql, (uuid4(), run.chat_id, run.graph_thread_id))

    assert not await is_cleaned_up(run_sweeper_service, pool)


async def test_checkpoints_of_a_deleted_chat_are_deleted(
    run_sweeper_service: RunSweeperService,
    project_service: ProjectService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    run: Run,
) -> None:
    await project_service.delete_chat(ada_id, run.chat_id)

    assert await is_cleaned_up(run_sweeper_service, pool)

import asyncio
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from serch.application.runs.service import RUN_LEASE, RunService
from serch.application.runs.sweeper import RunSweeperService
from serch.domain.runs.errors import RunLostError
from serch.domain.runs.models import Run, Workflow
from serch.infrastructure.persistence.postgres.runs import PostgresRunUnitOfWork
from serch.infrastructure.persistence.postgres.sweeper import PostgresSweeperUnitOfWork
from tests.integration.support.connections import wait_until_blocked_by
from tests.integration.support.runs import expire_lease, make_run_older, read_outbox, read_run

SINGLE = Workflow("single", 1)


@pytest.fixture
def run_sweeper_service(pool: AsyncConnectionPool) -> RunSweeperService:
    return RunSweeperService(lambda: PostgresSweeperUnitOfWork(pool))


@pytest.fixture
async def queued_run(run_service: RunService, ada_id: UUID, chat_id: UUID) -> Run:
    """A run whose first job is in the outbox."""

    return await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)


async def claim_repeatedly(
    run_service: RunService,
    run_sweeper_service: RunSweeperService,
    pool: AsyncConnectionPool,
    run_id: UUID,
    attempts: int,
) -> Run:
    """
    Let workers claim a run and die, except for the last one.

    Returns:
        The run as the last worker claimed it.
    """

    for _ in range(attempts - 1):
        assert await run_service.claim_run(run_id) is not None
        await make_run_older(pool, run_id, timedelta(seconds=31))
        await run_sweeper_service.sweep_runs()

    run = await run_service.claim_run(run_id)
    assert run is not None

    return run


async def test_only_an_expired_lease_lets_another_worker_take_over(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
) -> None:
    first = await run_service.claim_run(queued_run.id)
    assert first is not None
    assert await run_service.claim_run(first.id) is None

    await expire_lease(pool, first.id)
    await run_service.renew_lease(first)
    await run_sweeper_service.sweep_runs()
    assert await run_service.claim_run(first.id) is None

    await expire_lease(pool, first.id)
    await run_sweeper_service.sweep_runs()
    assert await run_service.claim_run(first.id) is not None


async def test_worker_whose_run_was_queued_again_cannot_change_it(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
) -> None:
    run = await run_service.claim_run(queued_run.id)
    assert run is not None
    await expire_lease(pool, run.id)
    await run_sweeper_service.sweep_runs()
    before = await read_run(pool, run.id)
    jobs = await read_outbox(pool)

    with pytest.raises(RunLostError):
        await run_service.renew_lease(run)

    with pytest.raises(RunLostError):
        await run_service.complete_run(run, "Too late.", [], [])

    await run_service.release_run(run)

    assert before["status"] == "queued"
    assert await read_run(pool, run.id) == before
    assert await read_outbox(pool) == jobs


async def test_run_of_a_dead_worker_is_queued_again_once(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
) -> None:
    await run_service.claim_run(queued_run.id)
    await make_run_older(pool, queued_run.id, timedelta(seconds=25))
    await run_sweeper_service.sweep_runs()
    assert len(await read_outbox(pool)) == 1

    await make_run_older(pool, queued_run.id, timedelta(seconds=6))
    await run_sweeper_service.sweep_runs()
    await run_sweeper_service.sweep_runs()

    job = ("run", {"run_id": str(queued_run.id)})
    assert await read_outbox(pool) == [job, job]
    assert await run_service.claim_run(queued_run.id) is not None


@pytest.mark.parametrize("is_released", [False, True], ids=["never-claimed", "released"])
async def test_run_waiting_for_a_worker_gets_a_new_job_after_five_minutes(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
    is_released: bool,
) -> None:
    if is_released:
        run = await run_service.claim_run(queued_run.id)
        assert run is not None
        await run_service.release_run(run)

    jobs = await read_outbox(pool)

    await run_sweeper_service.sweep_runs()
    await make_run_older(pool, queued_run.id, timedelta(minutes=4, seconds=50))
    await run_sweeper_service.sweep_runs()
    assert await read_outbox(pool) == jobs

    await make_run_older(pool, queued_run.id, timedelta(seconds=11))
    await run_sweeper_service.sweep_runs()
    await run_sweeper_service.sweep_runs()
    assert len(await read_outbox(pool)) == len(jobs) + 1


async def test_run_fails_when_its_third_worker_dies(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
    queued_run: Run,
) -> None:
    await claim_repeatedly(run_service, run_sweeper_service, pool, queued_run.id, 2)
    await make_run_older(pool, queued_run.id, timedelta(seconds=31))
    await run_sweeper_service.sweep_runs()
    assert (await read_run(pool, queued_run.id))["status"] == "queued"

    await run_service.claim_run(queued_run.id)
    await make_run_older(pool, queued_run.id, timedelta(seconds=31))
    jobs = await read_outbox(pool)
    await run_sweeper_service.sweep_runs()

    stored = await read_run(pool, queued_run.id)
    assert (stored["status"], stored["error_code"]) == ("failed", "too-many-attempts")
    assert await read_outbox(pool) == jobs
    await run_service.start_run(ada_id, chat_id, uuid4(), "And?", SINGLE)


async def test_run_that_its_third_worker_handed_over_does_not_fail(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
) -> None:
    run = await claim_repeatedly(run_service, run_sweeper_service, pool, queued_run.id, 3)
    await run_service.release_run(run)
    await run_sweeper_service.sweep_runs()

    assert await run_service.claim_run(run.id) is not None


@pytest.mark.parametrize("attempts", [1, 3])
async def test_cancelled_run_of_a_dead_worker_ends_as_cancelled(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    queued_run: Run,
    attempts: int,
) -> None:
    await claim_repeatedly(run_service, run_sweeper_service, pool, queued_run.id, attempts)
    jobs = await read_outbox(pool)
    await run_service.cancel_run(ada_id, queued_run.id)
    await run_sweeper_service.sweep_runs()
    assert (await read_run(pool, queued_run.id))["status"] == "running"

    await make_run_older(pool, queued_run.id, timedelta(seconds=31))
    await run_sweeper_service.sweep_runs()

    stored = await read_run(pool, queued_run.id)
    assert (stored["status"], stored["error_code"]) == ("cancelled", None)
    assert await read_outbox(pool) == jobs


async def test_run_handed_over_after_the_user_cancelled_it_ends_as_cancelled(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    queued_run: Run,
) -> None:
    run = await run_service.claim_run(queued_run.id)
    assert run is not None
    await run_service.cancel_run(ada_id, run.id)
    await run_service.release_run(run)
    await run_sweeper_service.sweep_runs()

    assert (await read_run(pool, run.id))["status"] == "cancelled"


@pytest.mark.parametrize("attempts", [1, 3])
async def test_worker_that_renews_its_lease_during_a_sweep_keeps_the_run(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    queued_run: Run,
    attempts: int,
) -> None:
    run = await claim_repeatedly(run_service, run_sweeper_service, pool, queued_run.id, attempts)
    await make_run_older(pool, run.id, timedelta(seconds=31))
    jobs = await read_outbox(pool)

    async with PostgresRunUnitOfWork(pool) as uow:
        await uow.run_repo.renew_lease(run.id, run.attempt, RUN_LEASE)
        sweep = asyncio.create_task(run_sweeper_service.sweep_runs())
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    await asyncio.wait_for(sweep, timeout=5)

    assert await read_outbox(pool) == jobs
    assert await run_service.renew_lease(run) is False


async def test_run_cancelled_while_a_sweep_gives_up_on_it_does_not_fail(
    run_sweeper_service: RunSweeperService,
    run_service: RunService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    queued_run: Run,
) -> None:
    run = await claim_repeatedly(run_service, run_sweeper_service, pool, queued_run.id, 3)
    await make_run_older(pool, run.id, timedelta(seconds=31))

    async with PostgresRunUnitOfWork(pool) as uow:
        assert await uow.run_repo.cancel_run(ada_id, run.id)
        sweep = asyncio.create_task(run_sweeper_service.sweep_runs())
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    await asyncio.wait_for(sweep, timeout=5)
    await run_sweeper_service.sweep_runs()

    assert (await read_run(pool, run.id))["status"] == "cancelled"


async def test_two_relays_sweeping_at_once_queue_a_run_once(
    run_sweeper_service: RunSweeperService, pool: AsyncConnectionPool, queued_run: Run
) -> None:
    await make_run_older(pool, queued_run.id, timedelta(minutes=6))

    async with PostgresSweeperUnitOfWork(pool) as uow:
        assert await uow.stalled_run_repo.requeue_stalled_runs(timedelta(minutes=5)) == [
            queued_run.id
        ]

        second_sweep = asyncio.create_task(run_sweeper_service.sweep_runs())
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

    await asyncio.wait_for(second_sweep, timeout=5)

    assert len(await read_outbox(pool)) == 1

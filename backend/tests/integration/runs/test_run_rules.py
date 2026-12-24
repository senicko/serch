from collections.abc import Awaitable, Callable
from uuid import UUID, uuid4

import pytest
from psycopg.errors import CheckViolation
from psycopg_pool import AsyncConnectionPool

from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.domain.projects.errors import ChatNotFoundError
from serch.domain.runs.errors import (
    ChatHasActiveRunError,
    RunIdTakenError,
    RunLostError,
    RunNotFoundError,
)
from serch.domain.runs.models import Run, Workflow
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from tests.integration.support.runs import expire_lease, read_messages, read_outbox, read_run

SINGLE = Workflow("single", 1)
EVENTS = [{"type": "RUN_STARTED"}]


async def start_and_claim(run_service: RunService, user_id: UUID, chat_id: UUID) -> Run:
    """Start a run in a chat and claim it as its first worker."""

    started = await run_service.start_run(user_id, chat_id, uuid4(), "Why?", SINGLE)
    run = await run_service.claim_run(started.id)
    assert run is not None

    return run


async def test_starting_a_run_saves_the_question_and_one_job(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run_id = uuid4()
    await run_service.start_run(ada_id, chat_id, run_id, "Why?", SINGLE)

    assert await read_messages(pool, chat_id) == [("user", "Why?")]
    assert await read_outbox(pool) == [("research", {"run_id": str(run_id)})]


async def test_second_question_waits_until_the_first_run_has_ended(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await start_and_claim(run_service, ada_id, chat_id)

    with pytest.raises(ChatHasActiveRunError):
        await run_service.start_run(ada_id, chat_id, uuid4(), "And?", SINGLE)

    assert await read_messages(pool, chat_id) == [("user", "Why?")]
    assert len(await read_outbox(pool)) == 1

    await run_service.complete_run(run, "Because.", EVENTS)
    await run_service.start_run(ada_id, chat_id, uuid4(), "And?", SINGLE)


async def test_run_id_of_another_chat_is_refused(
    run_service: RunService,
    project_service: ProjectService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    project = await project_service.create_project(ada_id, "Memory")
    other_chat = await project_service.create_chat(ada_id, project.id, None)

    with pytest.raises(RunIdTakenError):
        await run_service.start_run(ada_id, other_chat.id, run.id, "Why?", SINGLE)

    assert await read_messages(pool, other_chat.id) == []


async def test_other_users_cannot_start_or_cancel_a_run(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    async with PostgresAuthUnitOfWork(pool) as uow:
        bob = await uow.auth_repo.get_or_create_user("bob@example.com")
        await uow.commit()

    with pytest.raises(ChatNotFoundError):
        await run_service.start_run(bob.id, chat_id, uuid4(), "Why?", SINGLE)

    assert await read_messages(pool, chat_id) == []

    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    before = await read_run(pool, run.id)

    with pytest.raises(RunNotFoundError):
        await run_service.cancel_run(bob.id, run.id)

    assert await read_run(pool, run.id) == before


async def test_only_an_expired_lease_lets_another_worker_take_over(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    first = await start_and_claim(run_service, ada_id, chat_id)
    assert await run_service.claim_run(first.id) is None

    await expire_lease(pool, first.id)
    await run_service.renew_lease(first)
    assert await run_service.claim_run(first.id) is None

    await expire_lease(pool, first.id)
    assert await run_service.claim_run(first.id) is not None


@pytest.mark.parametrize(
    "use_run",
    [
        lambda service, run: service.renew_lease(run),
        lambda service, run: service.complete_run(run, "Too late.", EVENTS),
        lambda service, run: service.end_cancelled_run(run, EVENTS),
        lambda service, run: service.fail_run(run, "run-failed", EVENTS),
    ],
    ids=["renew", "complete", "cancel", "fail"],
)
async def test_worker_that_lost_its_run_cannot_change_it(
    run_service: RunService,
    pool: AsyncConnectionPool,
    ada_id: UUID,
    chat_id: UUID,
    use_run: Callable[[RunService, Run], Awaitable[object]],
) -> None:
    lost = await start_and_claim(run_service, ada_id, chat_id)
    await expire_lease(pool, lost.id)
    current = await run_service.claim_run(lost.id)
    assert current is not None
    before = await read_run(pool, lost.id)

    with pytest.raises(RunLostError):
        await use_run(run_service, lost)

    assert await read_run(pool, lost.id) == before

    await run_service.complete_run(current, "Because.", EVENTS)
    assert await read_messages(pool, chat_id) == [("user", "Why?"), ("assistant", "Because.")]


async def test_released_run_is_queued_for_another_worker(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    released = await start_and_claim(run_service, ada_id, chat_id)
    await run_service.release_run(released)

    job = ("research", {"run_id": str(released.id)})
    assert await read_outbox(pool) == [job, job]
    assert await run_service.claim_run(released.id) is not None

    await run_service.release_run(released)
    assert await read_outbox(pool) == [job, job]


async def test_completed_run_keeps_its_events(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await start_and_claim(run_service, ada_id, chat_id)
    await run_service.complete_run(run, "Because.", EVENTS)

    stored = await read_run(pool, run.id)
    assert (stored["status"], stored["events"]) == ("completed", [{"type": "RUN_STARTED"}])


async def test_run_is_not_completed_if_its_answer_cannot_be_saved(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await start_and_claim(run_service, ada_id, chat_id)

    with pytest.raises(CheckViolation):
        await run_service.complete_run(run, "", EVENTS)

    assert (await read_run(pool, run.id))["status"] == "running"


async def test_failed_run_keeps_its_error_and_events_and_frees_the_chat(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await start_and_claim(run_service, ada_id, chat_id)
    await run_service.fail_run(run, "run-timed-out", EVENTS)

    stored = await read_run(pool, run.id)
    assert (stored["status"], stored["error_code"], stored["events"]) == (
        "failed",
        "run-timed-out",
        [{"type": "RUN_STARTED"}],
    )
    assert await read_messages(pool, chat_id) == [("user", "Why?")]
    await run_service.start_run(ada_id, chat_id, uuid4(), "And?", SINGLE)


async def test_cancelling_a_queued_run_ends_it_at_once(
    run_service: RunService, ada_id: UUID, chat_id: UUID
) -> None:
    run = await run_service.start_run(ada_id, chat_id, uuid4(), "Why?", SINGLE)
    await run_service.cancel_run(ada_id, run.id)

    assert await run_service.claim_run(run.id) is None
    await run_service.start_run(ada_id, chat_id, uuid4(), "And?", SINGLE)


async def test_cancelling_a_running_run_tells_its_worker(
    run_service: RunService, pool: AsyncConnectionPool, ada_id: UUID, chat_id: UUID
) -> None:
    run = await start_and_claim(run_service, ada_id, chat_id)
    assert await run_service.renew_lease(run) is False

    await run_service.cancel_run(ada_id, run.id)
    assert (await read_run(pool, run.id))["status"] == "running"
    assert await run_service.renew_lease(run) is True

    await run_service.end_cancelled_run(run, EVENTS)
    stored = await read_run(pool, run.id)
    assert (stored["status"], stored["events"]) == ("cancelled", [{"type": "RUN_STARTED"}])
    assert await read_messages(pool, chat_id) == [("user", "Why?")]

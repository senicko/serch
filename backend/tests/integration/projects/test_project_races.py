import asyncio

import pytest
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

from serch.application.projects.service import OwnerOnlyProjectService
from serch.domain.projects.errors import ProjectNotFoundError
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from tests.integration.support.users import create_logged_in_client


async def wait_until_blocked_by(pool: AsyncConnectionPool, backend_pid: int) -> None:
    """Wait until another connection needs a lock that `backend_pid` holds."""

    sql = "SELECT 1 FROM pg_stat_activity WHERE %s = ANY (pg_blocking_pids(pid))"

    async with asyncio.timeout(5), pool.connection() as conn:
        while await (await conn.execute(sql, (backend_pid,))).fetchone() is None:
            await conn.rollback()
            await asyncio.sleep(0.01)


async def test_chat_cannot_be_created_in_a_project_that_is_being_deleted(
    app: ASGIApp, pool: AsyncConnectionPool
) -> None:
    user_id, _ = await create_logged_in_client(app, pool, "ada@example.com")
    project_service = OwnerOnlyProjectService(lambda: PostgresProjectUnitOfWork(pool))
    project = await project_service.create_project(user_id, "Attention")

    async with PostgresProjectUnitOfWork(pool) as uow:
        assert await uow.project_repo.delete_project(user_id, project.id)
        chat = asyncio.create_task(project_service.create_chat(user_id, project.id, None))
        await wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        await uow.commit()

        with pytest.raises(ProjectNotFoundError):
            await asyncio.wait_for(chat, timeout=5)

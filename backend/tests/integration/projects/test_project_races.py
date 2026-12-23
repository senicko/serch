import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from psycopg_pool import ConnectionPool

from serch.application.projects.service import OwnerOnlyProjectService
from serch.bootstrap import WebProcess
from serch.domain.projects.errors import ProjectNotFoundError
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from tests.integration.support.users import create_logged_in_client


def wait_until_blocked_by(pool: ConnectionPool, backend_pid: int) -> None:
    """Wait until another connection needs a lock that `backend_pid` holds."""

    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:
        with pool.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM pg_stat_activity WHERE %s = ANY (pg_blocking_pids(pid))",
                (backend_pid,),
            ).fetchone()

        if row is not None:
            return

        time.sleep(0.01)

    pytest.fail("No connection was blocked")


def test_chat_cannot_be_created_in_a_project_that_is_being_deleted(
    web: WebProcess, pool: ConnectionPool
) -> None:
    user_id, _ = create_logged_in_client(web, "ada@example.com")
    project_service = OwnerOnlyProjectService(lambda: PostgresProjectUnitOfWork(pool))
    project = project_service.create_project(user_id, "Attention")

    with ThreadPoolExecutor(1) as threads, PostgresProjectUnitOfWork(pool) as uow:
        assert uow.project_repo.delete_project(user_id, project.id)
        chat = threads.submit(project_service.create_chat, user_id, project.id, None)
        wait_until_blocked_by(pool, uow.connection.info.backend_pid)
        uow.commit()

        with pytest.raises(ProjectNotFoundError):
            chat.result(timeout=5)

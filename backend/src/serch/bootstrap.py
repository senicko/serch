from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool

from serch.application.auth.service import LoginCodeAuthService
from serch.application.projects.service import OwnerOnlyProjectService
from serch.config import Settings
from serch.infrastructure.email.smtp import SmtpMailer
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from serch.infrastructure.persistence.postgres.health import check_database
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork
from serch.transport.http.app import create_app


@dataclass(frozen=True)
class WebProcess:
    """The FastAPI app and the resources it uses."""

    app: FastAPI

    pool: AsyncConnectionPool
    """Open only while the app is running."""


def build_web(settings: Settings) -> WebProcess:
    """
    Build the web process.

    The app opens the database pool when it starts and closes it when it stops. It also starts
    while the database is unavailable.
    """

    pool = AsyncConnectionPool(settings.database_url, min_size=1, max_size=10, open=False)
    mailer = SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from)

    @asynccontextmanager
    async def keep_pool_open(_: FastAPI) -> AsyncGenerator[None]:
        async with pool:
            yield

    auth_service = LoginCodeAuthService(
        unit_of_work=lambda: PostgresAuthUnitOfWork(pool),
        mailer=mailer,
        secret_key=settings.secret_key.get_secret_value(),
    )

    project_service = OwnerOnlyProjectService(lambda: PostgresProjectUnitOfWork(pool))

    app = create_app(
        auth_service=auth_service,
        project_service=project_service,
        app_origin=settings.app_origin,
        check_health=lambda: check_database(pool),
        lifespan=keep_pool_open,
    )

    return WebProcess(app=app, pool=pool)

from collections.abc import AsyncGenerator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from psycopg_pool import AsyncConnectionPool

from serch.application.auth.ports import AuthService
from serch.application.auth.service import LoginCodeAuthService
from serch.application.projects.ports import ProjectService
from serch.application.projects.service import OwnerOnlyProjectService
from serch.config import Settings
from serch.infrastructure.email.smtp import SmtpMailer
from serch.infrastructure.persistence.postgres.auth import PostgresAuthUnitOfWork
from serch.infrastructure.persistence.postgres.projects import PostgresProjectUnitOfWork


@lru_cache
def load_settings() -> Settings:
    """Read the settings on the first call, then return the same ones."""

    return Settings()


async def get_settings() -> Settings:
    """Return the settings to a route or another dependency."""

    return load_settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]


async def open_pool(
    settings: Annotated[Settings, Depends(get_settings, scope="lifespan")],
) -> AsyncGenerator[AsyncConnectionPool]:
    """
    Keep a database pool open while the app runs.

    The app also starts while the database is unavailable.
    """

    async with AsyncConnectionPool(
        settings.database_url, min_size=1, max_size=10, open=False
    ) as pool:
        yield pool


PoolDep = Annotated[AsyncConnectionPool, Depends(open_pool, scope="lifespan")]


async def get_auth_service(settings: SettingsDep, pool: PoolDep) -> AuthService:
    return LoginCodeAuthService(
        unit_of_work=lambda: PostgresAuthUnitOfWork(pool),
        mailer=SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from),
        secret_key=settings.secret_key.get_secret_value(),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_project_service(pool: PoolDep) -> ProjectService:
    return OwnerOnlyProjectService(lambda: PostgresProjectUnitOfWork(pool))


ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]

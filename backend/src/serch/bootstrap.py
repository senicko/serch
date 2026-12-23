from dataclasses import dataclass

from flask import Flask
from psycopg_pool import ConnectionPool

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
    """The Flask app and the resources it uses."""

    app: Flask
    pool: ConnectionPool


def build_web(settings: Settings) -> WebProcess:
    """
    Build the web process and open the database pool.

    The caller must close `pool`.
    """

    pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=True)
    mailer = SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from)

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
    )

    return WebProcess(app=app, pool=pool)

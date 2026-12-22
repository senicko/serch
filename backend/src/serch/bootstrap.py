"""Composition root."""

from dataclasses import dataclass
from functools import partial

from psycopg_pool import ConnectionPool

from serch.auth import AuthService, AuthUnitOfWork
from serch.auth.smtp import SmtpMailer
from serch.config import Settings


@dataclass(frozen=True)
class WebServices:
    """Dependencies of the web process."""

    pool: ConnectionPool
    auth: AuthService
    app_origin: str


def build_web(settings: Settings) -> WebServices:
    """
    Build the web process dependencies and open the database pool.

    The caller must close `pool`.
    """

    pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=True)
    mailer = SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from)
    auth = AuthService(
        unit_of_work=partial(AuthUnitOfWork, pool),
        mailer=mailer,
        secret_key=settings.secret_key.get_secret_value(),
    )

    return WebServices(
        pool=pool,
        auth=auth,
        app_origin=settings.app_origin,
    )

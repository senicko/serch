"""The composition root: the only place that chooses concrete classes."""

from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from research.auth import AuthService
from research.auth.smtp import SmtpMailer
from research.config import Settings


@dataclass(frozen=True)
class WebServices:
    pool: ConnectionPool
    auth: AuthService
    cookie_secure: bool


def build_web(settings: Settings) -> WebServices:
    pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=True)
    mailer = SmtpMailer(settings.smtp_host, settings.smtp_port, settings.mail_from)
    auth = AuthService(pool, mailer, settings.secret_key.get_secret_value())

    return WebServices(pool=pool, auth=auth, cookie_secure=settings.cookie_secure)

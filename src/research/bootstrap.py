"""The composition root: the only place that chooses concrete classes."""

from dataclasses import dataclass

from psycopg_pool import ConnectionPool

from research.config import Settings


@dataclass(frozen=True)
class WebServices:
    pool: ConnectionPool
    cookie_secure: bool


def build_web(settings: Settings) -> WebServices:
    pool = ConnectionPool(settings.database_url, min_size=1, max_size=10, open=True)
    return WebServices(pool=pool, cookie_secure=settings.cookie_secure)

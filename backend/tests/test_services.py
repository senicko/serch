"""Check that the services in compose.yaml are reachable."""

import os

import psycopg
from redis import Redis

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://research:research@127.0.0.1:5432/research"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6380/0")


def test_postgres_runs_the_expected_major_version() -> None:
    with psycopg.connect(DATABASE_URL, connect_timeout=5) as conn:
        assert conn.info.server_version // 10_000 == 18


def test_redis_never_evicts_queued_jobs() -> None:
    with Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=5) as client:
        assert client.config_get("maxmemory-policy") == {"maxmemory-policy": "noeviction"}

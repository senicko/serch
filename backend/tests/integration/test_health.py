import pytest
from asgi_lifespan import LifespanManager
from httpx2 import AsyncClient

from serch.cmd.server import app
from serch.dependencies import get_settings, load_settings
from tests.support.clients import create_client


async def test_health_is_ok_with_a_working_database(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_health_fails_when_the_database_cannot_be_reached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unreachable_url = "postgresql://serch:serch@127.0.0.1:1/serch_test"
    settings = load_settings().model_copy(update={"database_url": unreachable_url})
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)

    async with LifespanManager(app) as manager:
        client = create_client(manager.app, raise_app_exceptions=False)
        assert (await client.get("/health")).status_code == 500

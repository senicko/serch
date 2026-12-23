from httpx2 import AsyncClient

from serch.config import Settings
from tests.integration.support.web import run_web
from tests.support.clients import create_client


async def test_health_is_ok_with_a_working_database(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_health_fails_when_the_database_cannot_be_reached(settings: Settings) -> None:
    unreachable_url = "postgresql://serch:serch@127.0.0.1:1/serch_test"
    unreachable_settings = settings.model_copy(update={"database_url": unreachable_url})

    async with run_web(unreachable_settings) as web:
        client = create_client(web.app, raise_app_exceptions=False)
        assert (await client.get("/health")).status_code == 500

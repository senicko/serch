from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from tests.support.clients import create_client

OTHER_ORIGINS = [
    "https://evil.example",
    "https://other.serch.example.com:8443",
    "https://app.serch.example.com",
    "http://app.serch.example.com:8443",
    "null",
]


async def test_app_may_read_responses_and_send_cookies(
    client: AsyncClient, app_origin: str
) -> None:
    response = await client.get("/auth/session", headers={"Origin": app_origin})
    assert response.status_code == 401
    assert response.headers["Access-Control-Allow-Origin"] == app_origin
    assert response.headers["Access-Control-Allow-Credentials"] == "true"
    assert "Origin" in response.headers["Vary"]


async def test_preflight_allows_changes_with_json_from_the_app(
    client: AsyncClient, app_origin: str
) -> None:
    headers = {
        "Origin": app_origin,
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "content-type",
    }
    response = await client.options("/auth/session", headers=headers)
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == app_origin
    assert response.headers["Access-Control-Allow-Credentials"] == "true"
    allowed_methods = set(response.headers["Access-Control-Allow-Methods"].split(", "))
    assert {"POST", "PATCH", "DELETE"} <= allowed_methods
    assert "Content-Type" in response.headers["Access-Control-Allow-Headers"].split(", ")


async def test_app_may_read_unexpected_errors(
    app: FastAPI, app_origin: str, auth_service: Mock
) -> None:
    auth_service.request_login_code.side_effect = ConnectionError
    client = create_client(app, raise_app_exceptions=False)
    response = await client.post(
        "/auth/codes", json={"email": "ada@example.com"}, headers={"Origin": app_origin}
    )
    assert response.status_code == 500
    assert response.headers["Access-Control-Allow-Origin"] == app_origin


@pytest.mark.parametrize("origin", OTHER_ORIGINS)
async def test_other_origins_are_refused(client: AsyncClient, origin: str) -> None:
    headers = {"Origin": origin}
    assert (await client.delete("/auth/session", headers=headers)).status_code == 403

    preflight_headers = headers | {"Access-Control-Request-Method": "DELETE"}

    for response in (
        await client.get("/auth/session", headers=headers),
        await client.options("/auth/session", headers=preflight_headers),
    ):
        assert "Access-Control-Allow-Origin" not in response.headers


async def test_requests_from_outside_a_browser_are_allowed(client: AsyncClient) -> None:
    assert (await client.delete("/auth/session")).status_code == 204

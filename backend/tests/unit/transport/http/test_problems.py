from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from serch.transport.http.problems import format_json_pointer
from tests.support.clients import create_client
from tests.unit.support.problems import assert_problem


async def test_invalid_fields_are_listed_with_their_location(client: AsyncClient) -> None:
    response = await client.post(
        "/auth/session",
        json={
            "login_id": "x",
            "code": "1",
        },
    )
    assert response.json()["type"] == "/problems/invalid-request"
    assert [error["pointer"] for error in response.json()["errors"]] == ["#/login_id", "#/code"]
    assert all(error["detail"] for error in response.json()["errors"])


async def test_malformed_json_is_not_reported_as_an_invalid_field(client: AsyncClient) -> None:
    headers = {"Content-Type": "application/json"}
    response = await client.post("/auth/session", content='{"code": ', headers=headers)
    assert_problem(response, 400, "about:blank")
    assert "errors" not in response.json()


@pytest.mark.parametrize("path", ["/missing", "/projects/", "/projects/not-an-id"])
async def test_unknown_address_is_not_found(client: AsyncClient, path: str) -> None:
    response = await client.get(path)
    assert_problem(response, 404, "about:blank")
    assert response.json()["title"] == "Not Found"


async def test_unexpected_errors_do_not_reveal_the_cause(app: FastAPI, auth_service: Mock) -> None:
    auth_service.request_login_code.side_effect = ConnectionError("password=secret")
    client = create_client(app, raise_app_exceptions=False)
    response = await client.post("/auth/codes", json={"email": "ada@example.com"})
    assert_problem(response, 500, "about:blank")
    assert "secret" not in response.text


@pytest.mark.parametrize(("location", "pointer"), [((), "#"), (("a/b", 0, "c~d"), "#/a~1b/0/c~0d")])
def test_json_pointer(location: tuple[int | str, ...], pointer: str) -> None:
    assert format_json_pointer(location) == pointer

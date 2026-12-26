from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from serch.dependencies import get_settings, load_settings
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import NewSession, User
from tests.unit.support.problems import assert_problem

USER = User(uuid4(), "ada@example.com")

LOGIN = {
    "login_id": str(uuid4()),
    "code": "123456",
}


async def test_too_many_codes_is_reported(client: AsyncClient, auth_service: Mock) -> None:
    auth_service.request_login_code.side_effect = TooManyLoginCodesError
    response = await client.post("/auth/codes", json={"email": USER.email})
    assert_problem(response, 429, "/problems/too-many-codes")


async def test_invalid_email_is_rejected(client: AsyncClient, auth_service: Mock) -> None:
    response = await client.post("/auth/codes", json={"email": "not-an-address"})
    assert response.status_code == 422
    auth_service.request_login_code.assert_not_called()


@pytest.mark.parametrize("code", ["12345", "1234567", "abcdef"])
async def test_malformed_code_is_not_counted_as_an_attempt(
    client: AsyncClient, auth_service: Mock, code: str
) -> None:
    assert (await client.post("/auth/session", json=LOGIN | {"code": code})).status_code == 422
    auth_service.log_in.assert_not_called()


async def test_wrong_code_is_unauthorized(client: AsyncClient, auth_service: Mock) -> None:
    auth_service.log_in.return_value = None
    response = await client.post("/auth/session", json=LOGIN)
    assert_problem(response, 401, "/problems/invalid-code")
    assert "Set-Cookie" not in response.headers


async def test_login_sets_a_protected_cookie(client: AsyncClient, auth_service: Mock) -> None:
    auth_service.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    response = await client.post("/auth/session", json=LOGIN)
    assert response.status_code == 201
    cookie = set(response.headers["Set-Cookie"].split("; "))
    assert {"__Host-session=token", "Max-Age=3600", "Path=/"} <= cookie
    assert {"HttpOnly", "Secure", "SameSite=lax"} <= cookie
    assert not any(part.startswith("Domain") for part in cookie)


async def test_cookie_works_without_https_on_localhost(
    app: FastAPI, client: AsyncClient, auth_service: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = load_settings().model_copy(update={"app_origin": "http://localhost:5173"})
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    auth_service.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    cookie = (await client.post("/auth/session", json=LOGIN)).headers["Set-Cookie"].split("; ")
    assert "session=token" in cookie
    assert "HttpOnly" in cookie
    assert "Secure" not in cookie


async def test_session_requires_a_login(client: AsyncClient) -> None:
    assert_problem(await client.get("/auth/session"), 401, "/problems/login-required")


async def test_logout_ends_the_session_and_removes_the_cookie(
    client: AsyncClient, auth_service: Mock
) -> None:
    auth_service.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    await client.post("/auth/session", json=LOGIN)
    assert client.cookies["__Host-session"] == "token"
    assert (await client.delete("/auth/session")).status_code == 204
    auth_service.log_out.assert_called_once_with("token")
    assert "__Host-session" not in client.cookies

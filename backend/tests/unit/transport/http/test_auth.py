from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import NewSession, User
from serch.transport.http.app import create_app

USER = User(uuid4(), "ada@example.com")
LOGIN = {"login_id": str(uuid4()), "code": "123456"}


def assert_problem(response: TestResponse, status: int, problem_type: str) -> None:
    assert response.content_type == "application/problem+json"
    assert response.json is not None
    assert response.status_code == response.json["status"] == status
    assert response.json["type"] == problem_type


def test_requesting_a_code_returns_the_login_id(client: FlaskClient, auth_service: Mock) -> None:
    login_id = uuid4()
    auth_service.request_login_code.return_value = login_id
    response = client.post("/auth/codes", json={"email": USER.email})
    assert (response.status_code, response.json) == (202, {"login_id": str(login_id)})
    auth_service.request_login_code.assert_called_once_with(USER.email)


def test_too_many_codes_is_reported(client: FlaskClient, auth_service: Mock) -> None:
    auth_service.request_login_code.side_effect = TooManyLoginCodesError
    response = client.post("/auth/codes", json={"email": USER.email})
    assert_problem(response, 429, "/problems/too-many-codes")


@pytest.mark.parametrize(
    "body", [{}, {"email": "not-an-address"}, {"email": "a@example.com\nBcc: b@example.com"}]
)
def test_invalid_email_is_rejected(
    client: FlaskClient, auth_service: Mock, body: dict[str, str]
) -> None:
    assert client.post("/auth/codes", json=body).status_code == 422
    auth_service.request_login_code.assert_not_called()


@pytest.mark.parametrize("code", ["12345", "1234567", "abcdef", ""])
def test_malformed_code_is_not_counted_as_an_attempt(
    client: FlaskClient, auth_service: Mock, code: str
) -> None:
    assert client.post("/auth/session", json=LOGIN | {"code": code}).status_code == 422
    auth_service.log_in.assert_not_called()


def test_wrong_code_is_unauthorized(client: FlaskClient, auth_service: Mock) -> None:
    auth_service.log_in.return_value = None
    response = client.post("/auth/session", json=LOGIN)
    assert_problem(response, 401, "/problems/invalid-code")
    assert "Set-Cookie" not in response.headers


def test_login_sets_a_protected_cookie(client: FlaskClient, auth_service: Mock) -> None:
    auth_service.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    response = client.post("/auth/session", json=LOGIN)
    assert response.status_code == 201
    cookie = set(response.headers["Set-Cookie"].split("; "))
    assert {"__Host-session=token", "Max-Age=3600", "Path=/"} <= cookie
    assert {"HttpOnly", "Secure", "SameSite=Lax"} <= cookie
    assert not any(part.startswith("Domain") for part in cookie)


def test_cookie_works_without_https_on_localhost(auth_service: Mock, check_health: Mock) -> None:
    client = create_app(auth_service, "http://localhost:5173", check_health).test_client()
    auth_service.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    cookie = client.post("/auth/session", json=LOGIN).headers["Set-Cookie"].split("; ")
    assert "session=token" in cookie
    assert "HttpOnly" in cookie
    assert "Secure" not in cookie


def test_session_shows_the_current_user(client: FlaskClient, auth_service: Mock) -> None:
    auth_service.find_user.return_value = USER
    client.set_cookie("__Host-session", "token")
    response = client.get("/auth/session")
    assert response.json == {"user": {"id": str(USER.id), "email": USER.email}}
    auth_service.find_user.assert_called_once_with("token")


def test_session_requires_a_login(client: FlaskClient) -> None:
    assert_problem(client.get("/auth/session"), 401, "/problems/login-required")


def test_logout_ends_the_session_and_removes_the_cookie(
    client: FlaskClient, auth_service: Mock
) -> None:
    client.set_cookie("__Host-session", "token")
    assert client.delete("/auth/session").status_code == 204
    auth_service.log_out.assert_called_once_with("token")
    assert client.get_cookie("__Host-session") is None

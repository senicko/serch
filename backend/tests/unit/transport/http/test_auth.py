from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from flask.testing import FlaskClient

from serch.domain.auth.errors import TooManyCodes
from serch.domain.auth.models import NewSession, User

USER = User(uuid4(), "ada@example.com")
LOGIN = {"login_id": str(uuid4()), "code": "123456"}


def test_requesting_a_code_returns_the_login_id(client: FlaskClient, auth: Mock) -> None:
    login_id = uuid4()
    auth.request_code.return_value = login_id
    response = client.post("/auth/codes", json={"email": USER.email})
    assert (response.status_code, response.json) == (202, {"login_id": str(login_id)})
    auth.request_code.assert_called_once_with(USER.email)


def test_too_many_codes_is_reported(client: FlaskClient, auth: Mock) -> None:
    auth.request_code.side_effect = TooManyCodes
    assert client.post("/auth/codes", json={"email": USER.email}).status_code == 429


@pytest.mark.parametrize(
    "body", [{}, {"email": "not-an-address"}, {"email": "a@example.com\nBcc: b@example.com"}]
)
def test_invalid_email_is_rejected(client: FlaskClient, auth: Mock, body: dict[str, str]) -> None:
    assert client.post("/auth/codes", json=body).status_code == 422
    auth.request_code.assert_not_called()


@pytest.mark.parametrize("code", ["12345", "1234567", "abcdef", ""])
def test_malformed_code_is_not_counted_as_an_attempt(
    client: FlaskClient, auth: Mock, code: str
) -> None:
    assert client.post("/auth/session", json=LOGIN | {"code": code}).status_code == 422
    auth.log_in.assert_not_called()


def test_wrong_code_is_unauthorized(client: FlaskClient, auth: Mock) -> None:
    auth.log_in.return_value = None
    response = client.post("/auth/session", json=LOGIN)
    assert response.status_code == 401
    assert "Set-Cookie" not in response.headers


def test_login_sets_a_protected_cookie(client: FlaskClient, auth: Mock) -> None:
    auth.log_in.return_value = NewSession("token", USER, timedelta(hours=1))
    response = client.post("/auth/session", json=LOGIN)
    assert response.status_code == 201
    cookie = set(response.headers["Set-Cookie"].split("; "))
    assert {"__Host-session=token", "Max-Age=3600", "Path=/"} <= cookie
    assert {"HttpOnly", "Secure", "SameSite=Lax"} <= cookie
    assert not any(part.startswith("Domain") for part in cookie)


def test_session_shows_the_current_user(client: FlaskClient, auth: Mock) -> None:
    auth.find_user.return_value = USER
    client.set_cookie("__Host-session", "token")
    response = client.get("/auth/session")
    assert response.json == {"user": {"id": str(USER.id), "email": USER.email}}
    auth.find_user.assert_called_once_with("token")


def test_session_requires_a_login(client: FlaskClient) -> None:
    assert client.get("/auth/session").status_code == 401


def test_logout_ends_the_session_and_removes_the_cookie(client: FlaskClient, auth: Mock) -> None:
    client.set_cookie("__Host-session", "token")
    assert client.delete("/auth/session").status_code == 204
    auth.log_out.assert_called_once_with("token")
    assert client.get_cookie("__Host-session") is None

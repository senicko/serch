"""Follow the login flow as a browser would, with email going through Mailpit."""

import re
from collections.abc import Iterator
from uuid import uuid4

import pytest
from flask.testing import FlaskClient
from mailpit import delete_mail, read_mail

from research.api import create_app
from research.bootstrap import build_web
from research.config import Settings


@pytest.fixture
def email() -> Iterator[str]:
    address = f"{uuid4()}@example.com"
    yield address
    delete_mail(address)


def submit_code(client: FlaskClient, email: str) -> str:
    """Log in and return the Set-Cookie header."""
    response = client.post("/auth/codes", json={"email": email})
    assert response.status_code == 202
    assert response.json is not None
    match = re.search(r"\b\d{6}\b", read_mail(email))
    assert match is not None
    login = {"login_id": response.json["login_id"], "code": match.group()}
    response = client.post("/auth/session", json=login)
    assert response.status_code == 201

    return response.headers["Set-Cookie"]


def test_log_in_and_out(client: FlaskClient, email: str) -> None:
    assert client.get("/auth/session").status_code == 401

    submit_code(client, email)
    response = client.get("/auth/session")
    assert response.json is not None
    assert response.json["user"]["email"] == email

    assert client.delete("/auth/session").status_code == 204
    assert client.get("/auth/session").status_code == 401


def test_logging_out_disables_a_copied_cookie(client: FlaskClient, email: str) -> None:
    submit_code(client, email)
    cookie = client.get_cookie("session")
    assert cookie is not None
    client.delete("/auth/session")
    client.set_cookie("session", cookie.value)
    assert client.get("/auth/session").status_code == 401


def test_session_cookie_is_protected(settings: Settings, client: FlaskClient, email: str) -> None:
    services = build_web(settings.model_copy(update={"cookie_secure": True}))

    try:
        cookie = submit_code(create_app(services).test_client(), email)
    finally:
        services.pool.close()

    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=Lax" in cookie


def test_wrong_login_id_is_unauthorized(client: FlaskClient) -> None:
    login = {"login_id": str(uuid4()), "code": "123456"}
    assert client.post("/auth/session", json=login).status_code == 401


@pytest.mark.parametrize(
    "body", [{}, {"email": "not-an-address"}, {"email": "a@example.com\nBcc: b@example.com"}]
)
def test_invalid_email_is_rejected(client: FlaskClient, body: dict[str, str]) -> None:
    assert client.post("/auth/codes", json=body).status_code == 422

"""Follow the login flow as a browser would, with email going through Mailpit."""

import re
from collections.abc import Iterator
from uuid import uuid4

import pytest
from flask.testing import FlaskClient

from tests.integration.support.mailpit import delete_mail, read_mail


@pytest.fixture
def email() -> Iterator[str]:
    address = f"{uuid4()}@example.com"
    yield address
    delete_mail(address)


def log_in_by_email(client: FlaskClient, email: str) -> str:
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

    log_in_by_email(client, email)
    response = client.get("/auth/session")
    assert response.json is not None
    assert response.json["user"]["email"] == email

    assert client.delete("/auth/session").status_code == 204
    assert client.get("/auth/session").status_code == 401


def test_logging_out_disables_a_copied_cookie(client: FlaskClient, email: str) -> None:
    log_in_by_email(client, email)
    cookie = client.get_cookie("__Host-session")
    assert cookie is not None
    client.delete("/auth/session")
    client.set_cookie("__Host-session", cookie.value)
    assert client.get("/auth/session").status_code == 401

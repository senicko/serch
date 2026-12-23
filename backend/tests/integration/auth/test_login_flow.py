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

    copied_cookie = client.get_cookie("__Host-session")
    assert copied_cookie is not None
    assert client.delete("/auth/session").status_code == 204
    assert client.get("/auth/session").status_code == 401

    client.set_cookie("__Host-session", copied_cookie.value)
    assert client.get("/auth/session").status_code == 401

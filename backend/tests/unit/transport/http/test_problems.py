from unittest.mock import Mock

import pytest
from flask.testing import FlaskClient

from serch.transport.http.requests import format_json_pointer


def test_invalid_fields_are_listed_with_their_location(client: FlaskClient) -> None:
    response = client.post("/auth/session", json={"login_id": "x", "code": "1"})
    assert response.json is not None
    assert response.json["type"] == "/problems/invalid-request"
    assert [error["pointer"] for error in response.json["errors"]] == ["#/login_id", "#/code"]
    assert all(error["detail"] for error in response.json["errors"])


def test_http_errors_use_the_standard_title(client: FlaskClient) -> None:
    response = client.get("/missing")
    assert response.content_type == "application/problem+json"
    assert response.json is not None
    assert response.json["type"] == "about:blank"
    assert response.json["title"] == "Not Found"
    assert response.json["status"] == response.status_code == 404


def test_error_headers_are_kept(client: FlaskClient) -> None:
    response = client.put("/health")
    assert response.status_code == 405
    assert "GET" in response.headers["Allow"]


def test_unexpected_errors_do_not_reveal_the_cause(client: FlaskClient, check_health: Mock) -> None:
    check_health.side_effect = ConnectionError("password=secret")
    response = client.get("/health")
    assert response.status_code == 500
    assert response.content_type == "application/problem+json"
    assert "secret" not in response.text


@pytest.mark.parametrize(
    ("location", "pointer"),
    [((), "#"), (("profile", "color"), "#/profile/color"), (("a/b", 0, "c~d"), "#/a~1b/0/c~0d")],
)
def test_json_pointer(location: tuple[int | str, ...], pointer: str) -> None:
    assert format_json_pointer(location) == pointer

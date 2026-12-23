import pytest
from flask.testing import FlaskClient

OTHER_ORIGINS = [
    "https://evil.example",
    "https://other.serch.example.com:8443",
    "https://app.serch.example.com",
    "http://app.serch.example.com:8443",
    "null",
]


def test_app_may_read_responses_and_send_cookies(client: FlaskClient, app_origin: str) -> None:
    response = client.get("/auth/session", headers={"Origin": app_origin})
    assert response.status_code == 401
    assert response.headers["Access-Control-Allow-Origin"] == app_origin
    assert response.headers["Access-Control-Allow-Credentials"] == "true"
    assert "Origin" in response.headers["Vary"]


def test_preflight_allows_changes_with_json_from_the_app(
    client: FlaskClient, app_origin: str
) -> None:
    response = client.options("/auth/session", headers={"Origin": app_origin})
    assert response.status_code == 200
    allowed_methods = set(response.headers["Access-Control-Allow-Methods"].split(", "))
    assert {"POST", "PATCH", "DELETE"} <= allowed_methods
    assert response.headers["Access-Control-Allow-Headers"] == "Content-Type"


@pytest.mark.parametrize("origin", OTHER_ORIGINS)
def test_other_origins_are_refused(client: FlaskClient, origin: str) -> None:
    headers = {"Origin": origin}
    assert client.delete("/auth/session", headers=headers).status_code == 403

    for response in (client.get("/health", headers=headers), client.options("/", headers=headers)):
        assert "Access-Control-Allow-Origin" not in response.headers


def test_requests_from_outside_a_browser_are_allowed(client: FlaskClient) -> None:
    assert client.delete("/auth/session").status_code == 204

import pytest
from flask.testing import FlaskClient
from pydantic import ValidationError

from research.config import Settings


def test_health_reaches_the_database(client: FlaskClient) -> None:
    response = client.get("/health")
    assert (response.status_code, response.json) == (200, {"status": "ok"})


def test_errors_are_json(client: FlaskClient) -> None:
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json is not None
    assert "error" in response.json


@pytest.mark.parametrize("origin", ["cross-site", "same-site"])
def test_other_sites_cannot_make_changes(client: FlaskClient, origin: str) -> None:
    assert client.post("/health", headers={"Sec-Fetch-Site": origin}).status_code == 403


def test_app_refuses_a_short_secret_key(settings: Settings) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate(settings.model_dump() | {"secret_key": "short"})

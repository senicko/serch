import pytest
from flask.testing import FlaskClient
from pydantic import ValidationError

from serch.config import Settings


def test_health_reaches_the_database(client: FlaskClient) -> None:
    response = client.get("/health")
    assert (response.status_code, response.json) == (200, {"status": "ok"})


def test_errors_are_json(client: FlaskClient) -> None:
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json is not None
    assert "error" in response.json


def test_app_refuses_a_short_secret_key(settings: Settings) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate(settings.model_dump() | {"secret_key": "short"})


def test_settings_hide_secrets_from_logs(settings: Settings) -> None:
    assert settings.database_url not in repr(settings)
    assert settings.secret_key.get_secret_value() not in repr(settings)

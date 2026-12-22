from unittest.mock import Mock

from flask.testing import FlaskClient


def test_health_is_ok_when_the_check_passes(client: FlaskClient, check_health: Mock) -> None:
    response = client.get("/health")
    assert (response.status_code, response.json) == (200, {"status": "ok"})
    check_health.assert_called_once_with()


def test_health_fails_without_revealing_the_cause(client: FlaskClient, check_health: Mock) -> None:
    check_health.side_effect = ConnectionError("password=secret")
    response = client.get("/health")
    assert response.status_code == 500
    assert "secret" not in response.text


def test_errors_are_json(client: FlaskClient) -> None:
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json is not None
    assert "error" in response.json

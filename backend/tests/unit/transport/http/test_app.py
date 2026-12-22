from unittest.mock import Mock

from flask.testing import FlaskClient


def test_health_is_ok_when_the_check_passes(client: FlaskClient, check_health: Mock) -> None:
    response = client.get("/health")
    assert (response.status_code, response.json) == (200, {"status": "ok"})
    check_health.assert_called_once_with()

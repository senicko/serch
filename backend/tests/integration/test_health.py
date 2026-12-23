from flask.testing import FlaskClient

from serch.bootstrap import build_web
from serch.config import Settings


def test_health_is_ok_with_a_working_database(client: FlaskClient) -> None:
    response = client.get("/health")
    assert (response.status_code, response.json) == (200, {"status": "ok"})


def test_health_fails_when_the_database_cannot_be_reached(settings: Settings) -> None:
    unreachable_url = "postgresql://serch:serch@127.0.0.1:1/serch_test"
    web = build_web(settings.model_copy(update={"database_url": unreachable_url}))

    try:
        assert web.app.test_client().get("/health").status_code == 500
    finally:
        web.pool.close()

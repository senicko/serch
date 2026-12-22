from unittest.mock import Mock, create_autospec

import pytest
from flask.testing import FlaskClient

from serch.application.auth.ports import AuthService
from serch.transport.http.app import create_app


@pytest.fixture
def app_origin() -> str:
    return "https://app.serch.localtest.me:8443"


@pytest.fixture
def auth() -> Mock:
    """Mock `AuthService` with no valid sessions."""

    auth = create_autospec(AuthService, instance=True)
    auth.find_user.return_value = None

    return auth


@pytest.fixture
def check_health() -> Mock:
    return Mock()


@pytest.fixture
def client(auth: Mock, app_origin: str, check_health: Mock) -> FlaskClient:
    return create_app(auth, app_origin, check_health).test_client()

from unittest.mock import Mock, create_autospec

import pytest
from flask.testing import FlaskClient

from serch.application.auth.ports import AuthService
from serch.application.projects.ports import ProjectService
from serch.transport.http.app import create_app


@pytest.fixture
def app_origin() -> str:
    return "https://app.serch.example.com:8443"


@pytest.fixture
def auth_service() -> Mock:
    """Mock `AuthService` with no valid sessions."""

    auth_service = create_autospec(AuthService, instance=True)
    auth_service.find_user.return_value = None

    return auth_service


@pytest.fixture
def project_service() -> Mock:
    return create_autospec(ProjectService, instance=True)


@pytest.fixture
def check_health() -> Mock:
    return Mock()


@pytest.fixture
def client(
    auth_service: Mock, project_service: Mock, app_origin: str, check_health: Mock
) -> FlaskClient:
    return create_app(auth_service, project_service, app_origin, check_health).test_client()

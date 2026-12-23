from unittest.mock import AsyncMock, Mock, create_autospec

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from serch.application.auth.ports import AuthService
from serch.application.projects.ports import ProjectService
from serch.transport.http.app import create_app
from tests.support.clients import create_client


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
def check_health() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def app(
    auth_service: Mock, project_service: Mock, app_origin: str, check_health: AsyncMock
) -> FastAPI:
    return create_app(auth_service, project_service, app_origin, check_health)


@pytest.fixture
def client(app: FastAPI) -> AsyncClient:
    return create_client(app)

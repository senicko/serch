from unittest.mock import Mock, create_autospec

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from serch.application.auth.service import AuthService
from serch.application.projects.service import ProjectService
from serch.dependencies import get_auth_service, get_project_service
from serch.main import app as serch_app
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
def app(auth_service: Mock, project_service: Mock, monkeypatch: pytest.MonkeyPatch) -> FastAPI:
    """The app with mocked services. It is not started, so it has no database pool."""

    monkeypatch.setitem(serch_app.dependency_overrides, get_auth_service, lambda: auth_service)
    monkeypatch.setitem(
        serch_app.dependency_overrides, get_project_service, lambda: project_service
    )

    return serch_app


@pytest.fixture
def client(app: FastAPI) -> AsyncClient:
    return create_client(app)

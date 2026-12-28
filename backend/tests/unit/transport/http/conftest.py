from collections.abc import AsyncGenerator
from unittest.mock import Mock, create_autospec

import pytest
from fastapi import FastAPI
from httpx2 import AsyncClient

from serch.application.auth.service import AuthService
from serch.application.documents.service import DocumentService
from serch.application.projects.service import ProjectService
from serch.application.runs.service import RunService
from serch.application.runs.streaming import RunStreamService
from serch.cmd.server import app as serch_app
from serch.dependencies import (
    get_auth_service,
    get_document_service,
    get_project_service,
    get_run_service,
    get_run_stream_service,
)
from serch.domain.runs.models import Run, RunEvent
from tests.support.clients import create_client
from tests.unit.support.users import USER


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
def document_service() -> Mock:
    return create_autospec(DocumentService, instance=True)


@pytest.fixture
def run_service() -> Mock:
    return create_autospec(RunService, instance=True)


@pytest.fixture
def run_stream_service() -> Mock:
    """Mock `RunStreamService` whose streams are empty."""

    async def stream_run(_: Run) -> AsyncGenerator[RunEvent]:
        for event in ():
            yield event

    run_stream_service = create_autospec(RunStreamService, instance=True)
    run_stream_service.stream_run.side_effect = stream_run

    return run_stream_service


@pytest.fixture
def app(
    auth_service: Mock,
    project_service: Mock,
    document_service: Mock,
    run_service: Mock,
    run_stream_service: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> FastAPI:
    """The app with mocked services. It is not started, so it has no database pool."""

    monkeypatch.setitem(serch_app.dependency_overrides, get_auth_service, lambda: auth_service)
    monkeypatch.setitem(
        serch_app.dependency_overrides, get_project_service, lambda: project_service
    )

    monkeypatch.setitem(
        serch_app.dependency_overrides, get_document_service, lambda: document_service
    )

    monkeypatch.setitem(serch_app.dependency_overrides, get_run_service, lambda: run_service)
    monkeypatch.setitem(
        serch_app.dependency_overrides, get_run_stream_service, lambda: run_stream_service
    )

    return serch_app


@pytest.fixture
def client(app: FastAPI) -> AsyncClient:
    return create_client(app)


@pytest.fixture
def user_client(client: AsyncClient, auth_service: Mock) -> AsyncClient:
    """Client logged in as `USER`."""

    auth_service.find_user.return_value = USER
    client.cookies.set("__Host-session", "token")
    return client

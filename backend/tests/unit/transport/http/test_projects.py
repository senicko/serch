from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from flask.testing import FlaskClient

from serch.domain.auth.models import User
from serch.domain.projects.errors import (
    ChatNotFoundError,
    ProjectHasDocumentsError,
    ProjectNotFoundError,
)
from serch.domain.projects.models import Chat, Message, Project
from tests.unit.support.problems import assert_problem

USER = User(uuid4(), "ada@example.com")
CREATED_AT = datetime(2026, 12, 23, 12, 30, tzinfo=UTC)
PROJECT = Project(uuid4(), "Attention", CREATED_AT)
CHAT = Chat(uuid4(), PROJECT.id, "Baselines", CREATED_AT)

PROJECT_JSON = {
    "id": str(PROJECT.id),
    "name": "Attention",
    "created_at": "2026-12-23T12:30:00+00:00",
}

PROJECTS = "/projects"
PROJECT_PATH = f"/projects/{PROJECT.id}"
CHATS = f"{PROJECT_PATH}/chats"
DOCUMENTS = f"{PROJECT_PATH}/documents"
CHAT_PATH = f"/chats/{CHAT.id}"
MESSAGES = f"{CHAT_PATH}/messages"

PROJECT_ROUTES = [
    ("GET", PROJECT_PATH, "get_project"),
    ("PATCH", PROJECT_PATH, "rename_project"),
    ("DELETE", PROJECT_PATH, "delete_project"),
    ("GET", DOCUMENTS, "list_documents"),
    ("POST", CHATS, "create_chat"),
    ("GET", CHATS, "list_chats"),
]
CHAT_ROUTES = [
    ("GET", CHAT_PATH, "get_chat"),
    ("PATCH", CHAT_PATH, "rename_chat"),
    ("DELETE", CHAT_PATH, "delete_chat"),
    ("GET", MESSAGES, "list_messages"),
]
ALL_ROUTES = [
    ("POST", PROJECTS, "create_project"),
    ("GET", PROJECTS, "list_projects"),
    *PROJECT_ROUTES,
    *CHAT_ROUTES,
]
PUBLIC_ROUTES = {
    ("GET", "/static/<path:filename>"),
    ("GET", "/health"),
    ("POST", "/auth/codes"),
    ("POST", "/auth/session"),
    ("DELETE", "/auth/session"),
}
INVALID_TEXTS = [
    ("POST", PROJECTS, "name", "  "),
    ("PATCH", PROJECT_PATH, "name", "  "),
    ("POST", CHATS, "title", "  "),
    ("PATCH", CHAT_PATH, "title", "  "),
    ("POST", PROJECTS, "name", "x" * 201),
    ("POST", PROJECTS, "name", "a\0b"),
    ("POST", CHATS, "title", None),
]


@pytest.fixture
def user_client(client: FlaskClient, auth_service: Mock) -> FlaskClient:
    """Client logged in as `USER`."""

    auth_service.find_user.return_value = USER
    client.set_cookie("__Host-session", "token")
    return client


@pytest.mark.parametrize(("method", "path", "operation"), ALL_ROUTES)
def test_every_route_requires_a_login(
    client: FlaskClient, project_service: Mock, method: str, path: str, operation: str
) -> None:
    response = client.open(path, method=method, json={"name": "A", "title": "A"})
    assert_problem(response, 401, "/problems/login-required")
    getattr(project_service, operation).assert_not_called()


def test_every_route_requires_a_login_or_is_listed_as_public(client: FlaskClient) -> None:
    url_map = client.application.url_map
    adapter = url_map.bind("")

    registered_routes = {
        (method, rule.rule)
        for rule in url_map.iter_rules()
        for method in (rule.methods or set()) - {"HEAD", "OPTIONS"}
    }
    login_routes = {
        (method, adapter.match(path, method, return_rule=True)[0].rule)
        for method, path, _ in ALL_ROUTES
    }

    assert registered_routes == login_routes | {("GET", "/auth/session")} | PUBLIC_ROUTES


@pytest.mark.parametrize(("method", "path", "operation"), PROJECT_ROUTES)
def test_missing_project_is_reported(
    user_client: FlaskClient, project_service: Mock, method: str, path: str, operation: str
) -> None:
    getattr(project_service, operation).side_effect = ProjectNotFoundError
    response = user_client.open(path, method=method, json={"name": "A", "title": "A"})
    assert_problem(response, 404, "/problems/project-not-found")


@pytest.mark.parametrize(("method", "path", "operation"), CHAT_ROUTES)
def test_missing_chat_is_reported(
    user_client: FlaskClient, project_service: Mock, method: str, path: str, operation: str
) -> None:
    getattr(project_service, operation).side_effect = ChatNotFoundError
    response = user_client.open(path, method=method, json={"title": "A"})
    assert_problem(response, 404, "/problems/chat-not-found")


@pytest.mark.parametrize(("method", "path", "field", "value"), INVALID_TEXTS)
def test_invalid_text_is_rejected(
    user_client: FlaskClient,
    project_service: Mock,
    method: str,
    path: str,
    field: str,
    value: str | None,
) -> None:
    response = user_client.open(path, method=method, json={field: value})
    assert_problem(response, 422, "/problems/invalid-request")
    assert response.json is not None
    assert [error["pointer"] for error in response.json["errors"]] == [f"#/{field}"]
    assert project_service.mock_calls == []


def test_renaming_a_chat_requires_a_title(user_client: FlaskClient, project_service: Mock) -> None:
    response = user_client.patch(CHAT_PATH, json={})
    assert_problem(response, 422, "/problems/invalid-request")
    assert project_service.mock_calls == []


def test_creating_a_project_trims_its_name(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.create_project.return_value = PROJECT
    response = user_client.post(PROJECTS, json={"name": f" {'x' * 200}\n"})
    assert (response.status_code, response.json) == (201, {"project": PROJECT_JSON})
    project_service.create_project.assert_called_once_with(USER.id, "x" * 200)


def test_project_with_documents_is_not_deleted(
    user_client: FlaskClient, project_service: Mock
) -> None:
    project_service.delete_project.side_effect = ProjectHasDocumentsError
    response = user_client.delete(PROJECT_PATH)
    assert_problem(response, 409, "/problems/project-has-documents")


def test_messages_use_the_ag_ui_format(user_client: FlaskClient, project_service: Mock) -> None:
    question = Message(UUID(int=1), "user", "Why?", [])
    answer = Message(UUID(int=2), "assistant", "Because.", ["chunk-1"])
    project_service.list_messages.return_value = [question, answer]
    response = user_client.get(MESSAGES)
    assert response.status_code == 200
    assert response.json == {
        "messages": [
            {"id": str(question.id), "role": "user", "content": "Why?"},
            {
                "id": str(answer.id),
                "role": "assistant",
                "content": "Because.",
                "metadata": {"serch.citations": ["chunk-1"]},
            },
        ]
    }
    project_service.list_messages.assert_called_once_with(USER.id, CHAT.id)

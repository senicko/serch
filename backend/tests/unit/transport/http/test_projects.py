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
from serch.domain.projects.models import Chat, Document, Message, Project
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
CHAT_JSON = {
    "id": str(CHAT.id),
    "project_id": str(PROJECT.id),
    "title": "Baselines",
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
LABEL_FIELDS = [
    ("POST", PROJECTS, "name"),
    ("PATCH", PROJECT_PATH, "name"),
    ("POST", CHATS, "title"),
    ("PATCH", CHAT_PATH, "title"),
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


@pytest.mark.parametrize(("method", "path", "field"), LABEL_FIELDS)
@pytest.mark.parametrize("value", ["", "  ", "x" * 201, "a\0b", "\ud800", None, 1])
def test_invalid_text_is_rejected(
    user_client: FlaskClient,
    project_service: Mock,
    method: str,
    path: str,
    field: str,
    value: object,
) -> None:
    response = user_client.open(path, method=method, json={field: value})
    assert_problem(response, 422, "/problems/invalid-request")
    assert response.json is not None
    assert [error["pointer"] for error in response.json["errors"]] == [f"#/{field}"]
    assert project_service.mock_calls == []


@pytest.mark.parametrize(
    ("method", "path"), [("POST", PROJECTS), ("PATCH", PROJECT_PATH), ("PATCH", CHAT_PATH)]
)
def test_name_and_new_title_are_required(
    user_client: FlaskClient, project_service: Mock, method: str, path: str
) -> None:
    response = user_client.open(path, method=method, json={})
    assert_problem(response, 422, "/problems/invalid-request")
    assert project_service.mock_calls == []


def test_creating_a_project_trims_its_name(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.create_project.return_value = PROJECT
    response = user_client.post(PROJECTS, json={"name": f" {'x' * 200}\n"})
    assert (response.status_code, response.json) == (201, {"project": PROJECT_JSON})
    project_service.create_project.assert_called_once_with(USER.id, "x" * 200)


def test_projects_are_listed(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.list_projects.return_value = [PROJECT]
    response = user_client.get(PROJECTS)
    assert (response.status_code, response.json) == (200, {"projects": [PROJECT_JSON]})
    project_service.list_projects.assert_called_once_with(USER.id)


def test_project_is_shown(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.get_project.return_value = PROJECT
    response = user_client.get(PROJECT_PATH)
    assert (response.status_code, response.json) == (200, {"project": PROJECT_JSON})
    project_service.get_project.assert_called_once_with(USER.id, PROJECT.id)


def test_project_is_renamed(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.rename_project.return_value = PROJECT
    response = user_client.patch(PROJECT_PATH, json={"name": " Attention "})
    assert (response.status_code, response.json) == (200, {"project": PROJECT_JSON})
    project_service.rename_project.assert_called_once_with(USER.id, PROJECT.id, "Attention")


def test_project_is_deleted(user_client: FlaskClient, project_service: Mock) -> None:
    response = user_client.delete(PROJECT_PATH)
    assert (response.status_code, response.data) == (204, b"")
    project_service.delete_project.assert_called_once_with(USER.id, PROJECT.id)


def test_project_with_documents_is_not_deleted(
    user_client: FlaskClient, project_service: Mock
) -> None:
    project_service.delete_project.side_effect = ProjectHasDocumentsError
    response = user_client.delete(PROJECT_PATH)
    assert_problem(response, 409, "/problems/project-has-documents")


def test_documents_are_listed(user_client: FlaskClient, project_service: Mock) -> None:
    document = Document(uuid4(), PROJECT.id, "paper.pdf", 1024, "queued", CREATED_AT)
    project_service.list_documents.return_value = [document]
    response = user_client.get(DOCUMENTS)
    assert response.status_code == 200
    assert response.json == {
        "documents": [
            {
                "id": str(document.id),
                "project_id": str(PROJECT.id),
                "file_name": "paper.pdf",
                "size_bytes": 1024,
                "status": "queued",
                "created_at": "2026-12-23T12:30:00+00:00",
            }
        ]
    }
    project_service.list_documents.assert_called_once_with(USER.id, PROJECT.id)


@pytest.mark.parametrize(("body", "title"), [({}, None), ({"title": " Baselines "}, "Baselines")])
def test_chat_is_created_with_an_optional_title(
    user_client: FlaskClient, project_service: Mock, body: dict[str, str], title: str | None
) -> None:
    project_service.create_chat.return_value = CHAT
    response = user_client.post(CHATS, json=body)
    assert (response.status_code, response.json) == (201, {"chat": CHAT_JSON})
    project_service.create_chat.assert_called_once_with(USER.id, PROJECT.id, title)


def test_chats_are_listed(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.list_chats.return_value = [CHAT]
    response = user_client.get(CHATS)
    assert (response.status_code, response.json) == (200, {"chats": [CHAT_JSON]})
    project_service.list_chats.assert_called_once_with(USER.id, PROJECT.id)


def test_chat_is_shown(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.get_chat.return_value = CHAT
    response = user_client.get(CHAT_PATH)
    assert (response.status_code, response.json) == (200, {"chat": CHAT_JSON})
    project_service.get_chat.assert_called_once_with(USER.id, CHAT.id)


def test_chat_is_renamed(user_client: FlaskClient, project_service: Mock) -> None:
    project_service.rename_chat.return_value = CHAT
    response = user_client.patch(CHAT_PATH, json={"title": " Baselines "})
    assert (response.status_code, response.json) == (200, {"chat": CHAT_JSON})
    project_service.rename_chat.assert_called_once_with(USER.id, CHAT.id, "Baselines")


def test_chat_is_deleted(user_client: FlaskClient, project_service: Mock) -> None:
    response = user_client.delete(CHAT_PATH)
    assert (response.status_code, response.data) == (204, b"")
    project_service.delete_chat.assert_called_once_with(USER.id, CHAT.id)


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

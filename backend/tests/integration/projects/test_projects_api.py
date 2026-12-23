from datetime import UTC, datetime, timedelta
from typing import Any, LiteralString
from uuid import uuid4

import pytest
from flask.testing import FlaskClient
from psycopg.rows import tuple_row
from psycopg_pool import ConnectionPool

from serch.bootstrap import WebProcess
from tests.integration.support.projects import insert_document, insert_message
from tests.integration.support.users import create_logged_in_client

NOW = datetime(2026, 12, 23, 12, tzinfo=UTC)
PROJECT_ROUTES = [
    ("GET", ""),
    ("PATCH", ""),
    ("DELETE", ""),
    ("GET", "/documents"),
    ("POST", "/chats"),
    ("GET", "/chats"),
]
CHAT_ROUTES = [("GET", ""), ("PATCH", ""), ("DELETE", ""), ("GET", "/messages")]
BODY = {"name": "Changed", "title": "Changed"}


@pytest.fixture
def ada(web: WebProcess) -> FlaskClient:
    return create_logged_in_client(web, "ada@example.com")[1]


@pytest.fixture
def bob(web: WebProcess) -> FlaskClient:
    return create_logged_in_client(web, "bob@example.com")[1]


def get_json(client: FlaskClient, path: str) -> dict[str, Any]:
    response = client.get(path)
    assert response.status_code == 200
    assert response.json is not None

    return response.json


def create_project(client: FlaskClient, name: str = "Attention") -> dict[str, str]:
    response = client.post("/projects", json={"name": name})
    assert response.status_code == 201
    assert response.json is not None

    return response.json["project"]


def create_chat(client: FlaskClient, project_id: str, **body: str) -> dict[str, str]:
    response = client.post(f"/projects/{project_id}/chats", json=body)
    assert response.status_code == 201
    assert response.json is not None

    return response.json["chat"]


def read_all_rows(pool: ConnectionPool) -> list[list[tuple[Any, ...]]]:
    """Return the content of every table that holds project data."""

    statements: list[LiteralString] = [
        "SELECT * FROM projects ORDER BY id",
        "SELECT * FROM documents ORDER BY id",
        "SELECT * FROM chats ORDER BY id",
        "SELECT * FROM messages ORDER BY id",
    ]

    with pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cursor:
        return [cursor.execute(sql).fetchall() for sql in statements]


def test_project_can_be_created_renamed_and_deleted(ada: FlaskClient) -> None:
    project = create_project(ada)
    path = f"/projects/{project['id']}"
    assert project["name"] == "Attention"
    assert get_json(ada, path) == {"project": project}

    response = ada.patch(path, json={"name": "Transformers"})
    renamed = project | {"name": "Transformers"}
    assert (response.status_code, response.json) == (200, {"project": renamed})
    assert get_json(ada, path) == {"project": renamed}

    assert ada.delete(path).status_code == 204
    assert ada.get(path).status_code == 404
    assert get_json(ada, "/projects") == {"projects": []}


def test_chat_can_be_created_renamed_and_deleted(ada: FlaskClient) -> None:
    project_id = create_project(ada)["id"]
    chat = create_chat(ada, project_id, title="Baselines")
    path = f"/chats/{chat['id']}"
    assert (chat["project_id"], chat["title"]) == (project_id, "Baselines")
    assert get_json(ada, path) == {"chat": chat}

    response = ada.patch(path, json={"title": "Results"})
    renamed = chat | {"title": "Results"}
    assert (response.status_code, response.json) == (200, {"chat": renamed})
    assert get_json(ada, path) == {"chat": renamed}

    assert ada.delete(path).status_code == 204
    assert ada.get(path).status_code == 404
    assert get_json(ada, f"/projects/{project_id}/chats") == {"chats": []}


def test_changes_affect_only_the_given_project_and_chat(ada: FlaskClient) -> None:
    kept = create_project(ada, "Kept")
    kept_chat = create_chat(ada, kept["id"], title="Kept")
    other = create_project(ada, "Other")
    other_chat = create_chat(ada, kept["id"], title="Other")

    ada.patch(f"/chats/{other_chat['id']}", json={"title": "Changed"})
    ada.delete(f"/chats/{other_chat['id']}")
    ada.patch(f"/projects/{other['id']}", json={"name": "Changed"})
    ada.delete(f"/projects/{other['id']}")

    assert get_json(ada, "/projects") == {"projects": [kept]}
    assert get_json(ada, f"/projects/{kept['id']}/chats") == {"chats": [kept_chat]}


def test_chat_without_a_title_gets_the_default(ada: FlaskClient) -> None:
    assert create_chat(ada, create_project(ada)["id"])["title"] == "New chat"


def test_projects_and_chats_are_listed_newest_first(ada: FlaskClient, pool: ConnectionPool) -> None:
    projects = [create_project(ada, name) for name in ("A", "B", "C")]
    chats = [create_chat(ada, projects[0]["id"], title=title) for title in ("A", "B", "C")]

    project_sql = "UPDATE projects SET created_at = %s WHERE id = %s"
    chat_sql = "UPDATE chats SET created_at = %s WHERE id = %s"

    with pool.connection() as conn:
        for age, project, chat in zip((1, 0, 0), projects, chats, strict=True):
            created_at = NOW - timedelta(days=age)
            conn.execute(project_sql, (created_at, project["id"]))
            conn.execute(chat_sql, (created_at, chat["id"]))

    listed_projects = get_json(ada, "/projects")["projects"]
    listed_chats = get_json(ada, f"/projects/{projects[0]['id']}/chats")["chats"]
    assert [project["name"] for project in listed_projects] == ["C", "B", "A"]
    assert [chat["title"] for chat in listed_chats] == ["C", "B", "A"]


def test_documents_are_listed_newest_first(ada: FlaskClient, pool: ConnectionPool) -> None:
    project_id = create_project(ada)["id"]
    path = f"/projects/{project_id}/documents"
    assert get_json(ada, path) == {"documents": []}

    newest = insert_document(pool, project_id, "newest.pdf", NOW)
    insert_document(pool, project_id, "oldest.pdf", NOW - timedelta(days=1))
    insert_document(pool, project_id, "tied.pdf", NOW)
    insert_document(pool, create_project(ada)["id"], "elsewhere.pdf", NOW)

    documents = get_json(ada, path)["documents"]
    names = [document["file_name"] for document in documents]
    assert names == ["tied.pdf", "newest.pdf", "oldest.pdf"]
    assert documents[1] == {
        "id": str(newest),
        "project_id": project_id,
        "file_name": "newest.pdf",
        "size_bytes": 1024,
        "status": "queued",
        "created_at": NOW.isoformat(),
    }


def test_messages_are_listed_oldest_first(ada: FlaskClient, pool: ConnectionPool) -> None:
    project_id = create_project(ada)["id"]
    chat_id = create_chat(ada, project_id)["id"]
    path = f"/chats/{chat_id}/messages"
    assert get_json(ada, path) == {"messages": []}

    second = insert_message(pool, chat_id, "user", "Second", NOW)
    third = insert_message(pool, chat_id, "assistant", "Third", NOW, ("chunk-1", "chunk-2"))
    first = insert_message(pool, chat_id, "user", "First", NOW - timedelta(days=1))
    insert_message(pool, create_chat(ada, project_id)["id"], "user", "Elsewhere", NOW)

    assert get_json(ada, path) == {
        "messages": [
            {"id": str(first), "role": "user", "content": "First"},
            {"id": str(second), "role": "user", "content": "Second"},
            {
                "id": str(third),
                "role": "assistant",
                "content": "Third",
                "metadata": {"serch.citations": ["chunk-1", "chunk-2"]},
            },
        ]
    }


def test_other_users_cannot_see_or_change_anything(
    ada: FlaskClient, bob: FlaskClient, pool: ConnectionPool
) -> None:
    project_id = create_project(ada)["id"]
    empty_project_id = create_project(ada, "Empty")["id"]
    chat_id = create_chat(ada, project_id)["id"]
    insert_document(pool, project_id, "paper.pdf", NOW)
    insert_message(pool, chat_id, "user", "Why?", NOW)
    bobs_project = create_project(bob, "Bob's")
    rows = read_all_rows(pool)

    for method, suffix in PROJECT_ROUTES:
        unknown = bob.open(f"/projects/{uuid4()}{suffix}", method=method, json=BODY)
        assert unknown.json is not None
        assert unknown.json["type"] == "/problems/project-not-found"

        for foreign_id in (project_id, empty_project_id):
            response = bob.open(f"/projects/{foreign_id}{suffix}", method=method, json=BODY)
            assert (response.status_code, response.json) == (404, unknown.json)

    for method, suffix in CHAT_ROUTES:
        unknown = bob.open(f"/chats/{uuid4()}{suffix}", method=method, json=BODY)
        response = bob.open(f"/chats/{chat_id}{suffix}", method=method, json=BODY)
        assert unknown.json is not None
        assert unknown.json["type"] == "/problems/chat-not-found"
        assert (response.status_code, response.json) == (404, unknown.json)

    assert get_json(bob, "/projects") == {"projects": [bobs_project]}
    assert read_all_rows(pool) == rows


def test_deleting_a_project_removes_its_chats_and_messages(
    ada: FlaskClient, pool: ConnectionPool
) -> None:
    project_id = create_project(ada)["id"]
    chat_id = create_chat(ada, project_id)["id"]
    insert_message(pool, chat_id, "user", "Why?", NOW)
    assert ada.delete(f"/projects/{project_id}").status_code == 204
    assert ada.get(f"/chats/{chat_id}").status_code == 404
    assert read_all_rows(pool) == [[], [], [], []]


def test_project_with_documents_is_not_deleted(ada: FlaskClient, pool: ConnectionPool) -> None:
    project_id = create_project(ada)["id"]
    chat_id = create_chat(ada, project_id)["id"]
    insert_document(pool, project_id, "paper.pdf", NOW)
    insert_message(pool, chat_id, "user", "Why?", NOW)
    rows = read_all_rows(pool)

    response = ada.delete(f"/projects/{project_id}")
    assert response.status_code == 409
    assert response.json is not None
    assert response.json["type"] == "/problems/project-has-documents"
    assert read_all_rows(pool) == rows

from datetime import UTC, datetime, timedelta
from typing import Any, LiteralString
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from psycopg.rows import tuple_row
from psycopg_pool import AsyncConnectionPool
from starlette.types import ASGIApp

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
async def ada(app: ASGIApp, pool: AsyncConnectionPool) -> AsyncClient:
    return (await create_logged_in_client(app, pool, "ada@example.com"))[1]


@pytest.fixture
async def bob(app: ASGIApp, pool: AsyncConnectionPool) -> AsyncClient:
    return (await create_logged_in_client(app, pool, "bob@example.com"))[1]


async def get_json(client: AsyncClient, path: str) -> dict[str, Any]:
    response = await client.get(path)
    assert response.status_code == 200
    return response.json()


async def create_project(client: AsyncClient, name: str = "Attention") -> dict[str, str]:
    response = await client.post("/projects", json={"name": name})
    assert response.status_code == 201
    return response.json()["project"]


async def create_chat(client: AsyncClient, project_id: str, **body: str) -> dict[str, str]:
    response = await client.post(f"/projects/{project_id}/chats", json=body)
    assert response.status_code == 201
    return response.json()["chat"]


async def read_all_rows(pool: AsyncConnectionPool) -> list[list[tuple[Any, ...]]]:
    """Return the content of every table that holds project data."""

    statements: list[LiteralString] = [
        "SELECT * FROM projects ORDER BY id",
        "SELECT * FROM documents ORDER BY id",
        "SELECT * FROM chats ORDER BY id",
        "SELECT * FROM messages ORDER BY id",
    ]

    async with pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cursor:
        return [await (await cursor.execute(sql)).fetchall() for sql in statements]


async def test_project_can_be_created_renamed_and_deleted(ada: AsyncClient) -> None:
    project = await create_project(ada)
    path = f"/projects/{project['id']}"
    assert project["name"] == "Attention"
    assert await get_json(ada, path) == {"project": project}

    response = await ada.patch(path, json={"name": "Transformers"})
    renamed = project | {"name": "Transformers"}
    assert (response.status_code, response.json()) == (200, {"project": renamed})
    assert await get_json(ada, path) == {"project": renamed}

    assert (await ada.delete(path)).status_code == 204
    assert (await ada.get(path)).status_code == 404
    assert await get_json(ada, "/projects") == {"projects": []}


async def test_chat_can_be_created_renamed_and_deleted(ada: AsyncClient) -> None:
    project_id = (await create_project(ada))["id"]
    chat = await create_chat(ada, project_id, title="Baselines")
    path = f"/chats/{chat['id']}"
    assert (chat["project_id"], chat["title"]) == (project_id, "Baselines")
    assert await get_json(ada, path) == {"chat": chat}

    response = await ada.patch(path, json={"title": "Results"})
    renamed = chat | {"title": "Results"}
    assert (response.status_code, response.json()) == (200, {"chat": renamed})
    assert await get_json(ada, path) == {"chat": renamed}

    assert (await ada.delete(path)).status_code == 204
    assert (await ada.get(path)).status_code == 404
    assert await get_json(ada, f"/projects/{project_id}/chats") == {"chats": []}


async def test_changes_affect_only_the_given_project_and_chat(ada: AsyncClient) -> None:
    kept = await create_project(ada, "Kept")
    kept_chat = await create_chat(ada, kept["id"], title="Kept")
    other = await create_project(ada, "Other")
    other_chat = await create_chat(ada, kept["id"], title="Other")

    await ada.patch(f"/chats/{other_chat['id']}", json={"title": "Changed"})
    await ada.delete(f"/chats/{other_chat['id']}")
    await ada.patch(f"/projects/{other['id']}", json={"name": "Changed"})
    await ada.delete(f"/projects/{other['id']}")

    assert await get_json(ada, "/projects") == {"projects": [kept]}
    assert await get_json(ada, f"/projects/{kept['id']}/chats") == {"chats": [kept_chat]}


async def test_chat_without_a_title_gets_the_default(ada: AsyncClient) -> None:
    assert (await create_chat(ada, (await create_project(ada))["id"]))["title"] == "New chat"


async def test_projects_and_chats_are_listed_newest_first(
    ada: AsyncClient, pool: AsyncConnectionPool
) -> None:
    projects = [await create_project(ada, name) for name in ("A", "B", "C")]
    chats = [await create_chat(ada, projects[0]["id"], title=title) for title in ("A", "B", "C")]

    project_sql = "UPDATE projects SET created_at = %s WHERE id = %s"
    chat_sql = "UPDATE chats SET created_at = %s WHERE id = %s"

    async with pool.connection() as conn:
        for age, project, chat in zip((1, 0, 0), projects, chats, strict=True):
            created_at = NOW - timedelta(days=age)
            await conn.execute(project_sql, (created_at, project["id"]))
            await conn.execute(chat_sql, (created_at, chat["id"]))

    listed_projects = (await get_json(ada, "/projects"))["projects"]
    listed_chats = (await get_json(ada, f"/projects/{projects[0]['id']}/chats"))["chats"]
    assert [project["name"] for project in listed_projects] == ["C", "B", "A"]
    assert [chat["title"] for chat in listed_chats] == ["C", "B", "A"]


async def test_documents_are_listed_newest_first(
    ada: AsyncClient, pool: AsyncConnectionPool
) -> None:
    project_id = (await create_project(ada))["id"]
    path = f"/projects/{project_id}/documents"
    assert await get_json(ada, path) == {"documents": []}

    newest = await insert_document(pool, project_id, "newest.pdf", NOW)
    await insert_document(pool, project_id, "oldest.pdf", NOW - timedelta(days=1))
    await insert_document(pool, project_id, "tied.pdf", NOW)
    await insert_document(pool, (await create_project(ada))["id"], "elsewhere.pdf", NOW)

    documents = (await get_json(ada, path))["documents"]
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


async def test_messages_are_listed_oldest_first(
    ada: AsyncClient, pool: AsyncConnectionPool
) -> None:
    project_id = (await create_project(ada))["id"]
    chat_id = (await create_chat(ada, project_id))["id"]
    path = f"/chats/{chat_id}/messages"
    assert await get_json(ada, path) == {"messages": []}

    second = await insert_message(pool, chat_id, "user", "Second", NOW)
    third = await insert_message(pool, chat_id, "assistant", "Third", NOW, ("chunk-1", "chunk-2"))
    first = await insert_message(pool, chat_id, "user", "First", NOW - timedelta(days=1))
    await insert_message(pool, (await create_chat(ada, project_id))["id"], "user", "Elsewhere", NOW)

    assert await get_json(ada, path) == {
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


async def test_other_users_cannot_see_or_change_anything(
    ada: AsyncClient, bob: AsyncClient, pool: AsyncConnectionPool
) -> None:
    project_id = (await create_project(ada))["id"]
    empty_project_id = (await create_project(ada, "Empty"))["id"]
    chat_id = (await create_chat(ada, project_id))["id"]
    await insert_document(pool, project_id, "paper.pdf", NOW)
    await insert_message(pool, chat_id, "user", "Why?", NOW)
    bobs_project = await create_project(bob, "Bob's")
    rows = await read_all_rows(pool)

    for method, suffix in PROJECT_ROUTES:
        unknown = await bob.request(method, f"/projects/{uuid4()}{suffix}", json=BODY)
        assert unknown.json()["type"] == "/problems/project-not-found"

        for foreign_id in (project_id, empty_project_id):
            response = await bob.request(method, f"/projects/{foreign_id}{suffix}", json=BODY)
            assert (response.status_code, response.json()) == (404, unknown.json())

    for method, suffix in CHAT_ROUTES:
        unknown = await bob.request(method, f"/chats/{uuid4()}{suffix}", json=BODY)
        response = await bob.request(method, f"/chats/{chat_id}{suffix}", json=BODY)
        assert unknown.json()["type"] == "/problems/chat-not-found"
        assert (response.status_code, response.json()) == (404, unknown.json())

    assert await get_json(bob, "/projects") == {"projects": [bobs_project]}
    assert await read_all_rows(pool) == rows


async def test_deleting_a_project_removes_its_chats_and_messages(
    ada: AsyncClient, pool: AsyncConnectionPool
) -> None:
    project_id = (await create_project(ada))["id"]
    chat_id = (await create_chat(ada, project_id))["id"]
    await insert_message(pool, chat_id, "user", "Why?", NOW)
    assert (await ada.delete(f"/projects/{project_id}")).status_code == 204
    assert (await ada.get(f"/chats/{chat_id}")).status_code == 404
    assert await read_all_rows(pool) == [[], [], [], []]


async def test_project_with_documents_is_not_deleted(
    ada: AsyncClient, pool: AsyncConnectionPool
) -> None:
    project_id = (await create_project(ada))["id"]
    chat_id = (await create_chat(ada, project_id))["id"]
    await insert_document(pool, project_id, "paper.pdf", NOW)
    await insert_message(pool, chat_id, "user", "Why?", NOW)
    rows = await read_all_rows(pool)

    response = await ada.delete(f"/projects/{project_id}")
    assert response.status_code == 409
    assert response.json()["type"] == "/problems/project-has-documents"
    assert await read_all_rows(pool) == rows

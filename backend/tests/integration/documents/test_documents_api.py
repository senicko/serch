from uuid import uuid4

from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool

from tests.integration.support.documents import (
    list_file_deletions,
    read_document_rows,
    send_file,
    start_upload,
    upload_document,
)

PDF = b"%PDF-1.7 attention"


async def list_statuses(client: AsyncClient, project_id: str) -> dict[str, str]:
    """Return the status of each document in a project by its ID."""

    documents = (await client.get(f"/projects/{project_id}/documents")).json()["documents"]
    return {document["id"]: document["status"] for document in documents}


async def test_uploaded_document_is_queued(ada: AsyncClient, project_id: str) -> None:
    started = (await start_upload(ada, project_id, PDF)).json()
    document_id = started["document"]["id"]
    assert await list_statuses(ada, project_id) == {document_id: "uploading"}

    await send_file(started["upload"], PDF)
    finished = await ada.post(f"/documents/{document_id}/complete")
    repeated = await ada.post(f"/documents/{document_id}/complete")

    assert finished.status_code == repeated.status_code == 202
    assert finished.json() == repeated.json()
    assert finished.json()["document"] == started["document"] | {"status": "queued"}
    assert await list_statuses(ada, project_id) == {document_id: "queued"}


async def test_same_file_is_not_added_to_a_project_twice(ada: AsyncClient, project_id: str) -> None:
    document_id = await upload_document(ada, project_id, PDF)

    again = (await start_upload(ada, project_id, PDF, "copy.pdf")).json()
    assert (again["document"]["id"], again["document"]["file_name"]) == (document_id, "paper.pdf")
    assert again["upload"] is None

    other_project = (await ada.post("/projects", json={"name": "Other"})).json()["project"]
    elsewhere = (await start_upload(ada, other_project["id"], PDF)).json()
    assert elsewhere["document"]["id"] != document_id


async def test_interrupted_upload_can_be_started_again(ada: AsyncClient, project_id: str) -> None:
    interrupted = (await start_upload(ada, project_id, PDF)).json()
    document_id = interrupted["document"]["id"]

    response = await ada.post(f"/documents/{document_id}/complete")
    assert response.status_code == 409
    assert response.json()["type"] == "/problems/document-not-uploaded"

    assert await upload_document(ada, project_id, PDF) == document_id
    assert await list_statuses(ada, project_id) == {document_id: "queued"}


async def test_file_that_is_not_a_pdf_is_refused(
    ada: AsyncClient, pool: AsyncConnectionPool, project_id: str
) -> None:
    content = b"MZ not a paper"
    started = (await start_upload(ada, project_id, content)).json()
    document_id = started["document"]["id"]
    await send_file(started["upload"], content)

    response = await ada.post(f"/documents/{document_id}/complete")
    assert response.status_code == 422
    assert response.json()["type"] == "/problems/invalid-document"
    assert await list_statuses(ada, project_id) == {}
    assert await list_file_deletions(pool) == [
        f"documents/{document_id}/chunks.json",
        f"documents/{document_id}/original.pdf",
        f"documents/{document_id}/parsed.json",
    ]


async def test_other_users_cannot_add_finish_or_delete_documents(
    ada: AsyncClient, bob: AsyncClient, pool: AsyncConnectionPool, project_id: str
) -> None:
    await upload_document(ada, project_id, PDF)
    started = (await start_upload(ada, project_id, b"%PDF-1.7 other")).json()
    await send_file(started["upload"], b"%PDF-1.7 other")
    rows = await read_document_rows(pool)

    unknown = await start_upload(bob, str(uuid4()), b"%PDF-1.7 bob")
    foreign = await start_upload(bob, project_id, b"%PDF-1.7 bob")
    assert unknown.json()["type"] == "/problems/project-not-found"
    assert (foreign.status_code, foreign.json()) == (404, unknown.json())

    for method, suffix in (("POST", "/complete"), ("DELETE", "")):
        unknown = await bob.request(method, f"/documents/{uuid4()}{suffix}")
        foreign = await bob.request(method, f"/documents/{started['document']['id']}{suffix}")
        assert unknown.json()["type"] == "/problems/document-not-found"
        assert (foreign.status_code, foreign.json()) == (404, unknown.json())

    assert await read_document_rows(pool) == rows
    assert await list_file_deletions(pool) == []

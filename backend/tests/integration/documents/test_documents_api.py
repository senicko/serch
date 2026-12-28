from uuid import UUID, uuid4

from httpx2 import AsyncClient
from psycopg_pool import AsyncConnectionPool

from serch.application.documents.files import CHUNKS_ADAPTER, get_chunks_key
from serch.domain.ingestion.models import Chunk, Region
from serch.infrastructure.storage.s3 import S3FileStorage
from tests.integration.support.documents import (
    list_document_deletions,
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
    assert await list_document_deletions(pool) == [document_id]


async def test_file_can_be_downloaded_once_it_has_arrived(
    ada: AsyncClient, project_id: str
) -> None:
    started = (await start_upload(ada, project_id, PDF)).json()
    path = f"/documents/{started['document']['id']}/file"
    assert (await ada.get(path)).json()["type"] == "/problems/document-not-uploaded"

    await upload_document(ada, project_id, PDF)

    async with AsyncClient() as browser:
        file = await browser.get((await ada.get(path)).json()["url"])

    assert (file.status_code, file.content) == (200, PDF)


async def test_chunk_is_shown_only_to_its_owner(
    ada: AsyncClient, bob: AsyncClient, project_id: str, file_storage: S3FileStorage
) -> None:
    document_id = await upload_document(ada, project_id, PDF)
    chunks = [
        Chunk(position, ["3 Method"], f"Text {position}", [Region(4, 0.1, 0.2, 0.9, 0.3)], False)
        for position in (0, 1)
    ]
    path = f"/chunks/{document_id}-1"
    assert (await ada.get(path)).json()["type"] == "/problems/chunk-not-found"

    await file_storage.save(get_chunks_key(UUID(document_id)), CHUNKS_ADAPTER.dump_json(chunks))

    assert (await ada.get(path)).json() == {
        "chunk": {
            "id": f"{document_id}-1",
            "document_id": document_id,
            "file_name": "paper.pdf",
            "headings": ["3 Method"],
            "text": "Text 1",
            "regions": [
                {
                    "page_number": 4,
                    "left": 0.1,
                    "top": 0.2,
                    "right": 0.9,
                    "bottom": 0.3,
                }
            ],
        }
    }

    for unknown_id in (f"{document_id}-2", f"{document_id}", "1"):
        response = await ada.get(f"/chunks/{unknown_id}")
        assert response.status_code == 404
        assert response.json()["type"] == "/problems/chunk-not-found"

    foreign = await bob.get(path)
    assert (foreign.status_code, foreign.json()["type"]) == (404, "/problems/document-not-found")


async def test_other_users_cannot_add_finish_open_or_delete_documents(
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

    for method, suffix in (("POST", "/complete"), ("GET", "/file"), ("DELETE", "")):
        unknown = await bob.request(method, f"/documents/{uuid4()}{suffix}")
        foreign = await bob.request(method, f"/documents/{started['document']['id']}{suffix}")
        assert unknown.json()["type"] == "/problems/document-not-found"
        assert (foreign.status_code, foreign.json()) == (404, unknown.json())

    assert await read_document_rows(pool) == rows
    assert await list_document_deletions(pool) == []

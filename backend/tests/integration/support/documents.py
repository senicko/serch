from hashlib import sha256
from typing import Any

from httpx2 import AsyncClient, Response
from psycopg.rows import tuple_row
from psycopg_pool import AsyncConnectionPool


async def start_upload(
    client: AsyncClient, project_id: str, content: bytes, file_name: str = "paper.pdf"
) -> Response:
    """Announce a file to the API."""

    return await client.post(
        f"/projects/{project_id}/documents",
        json={
            "file_name": file_name,
            "size_bytes": len(content),
            "sha256": sha256(content).hexdigest(),
        },
    )


async def send_file(upload: dict[str, Any], content: bytes) -> None:
    """Send a file to the storage, as a browser does."""

    async with AsyncClient() as client:
        response = await client.put(upload["url"], content=content, headers=upload["headers"])
        assert response.status_code == 200


async def upload_document(client: AsyncClient, project_id: str, content: bytes) -> str:
    """Upload a file completely and return the ID of its document."""

    started = (await start_upload(client, project_id, content)).json()
    await send_file(started["upload"], content)
    document_id = started["document"]["id"]
    assert (await client.post(f"/documents/{document_id}/complete")).status_code == 202

    return document_id


async def read_document_rows(pool: AsyncConnectionPool) -> list[tuple[Any, ...]]:
    sql = "SELECT * FROM documents ORDER BY id"

    async with pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cursor:
        return await (await cursor.execute(sql)).fetchall()


async def list_file_deletions(pool: AsyncConnectionPool) -> list[str]:
    """Return the keys of the files that must be deleted."""

    sql = "SELECT key FROM file_deletions ORDER BY key"

    async with pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cursor:
        return [key for (key,) in await (await cursor.execute(sql)).fetchall()]

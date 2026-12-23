from typing import Any

from httpx2 import AsyncClient, Response


async def call(method: str, path: str, params: dict[str, str] | None = None) -> Response:
    async with AsyncClient(base_url="http://127.0.0.1:8025", timeout=5) as client:
        response = await client.request(method, path, params=params)

    return response.raise_for_status()


async def search(method: str, recipient: str) -> Response:
    """Find, or delete, the messages sent to one recipient."""

    return await call(method, "/api/v1/search", {"query": f'to:"{recipient}"'})


async def inbox(recipient: str) -> list[dict[str, Any]]:
    return (await search("GET", recipient)).json()["messages"]


async def delete_mail(recipient: str) -> None:
    await search("DELETE", recipient)


async def read_mail(recipient: str) -> str:
    """Return the text of the newest message sent to one recipient."""

    message_id = (await inbox(recipient))[0]["ID"]
    return (await call("GET", f"/api/v1/message/{message_id}")).json()["Text"]

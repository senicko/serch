import asyncio
import json
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FakeOpenRouter:
    """An HTTP server that sends the same response to every request, in OpenRouter's format."""

    base_url: str = ""

    requests: list[dict[str, Any]] = field(default_factory=list)
    """Bodies of the received requests."""


def create_chunk(text: str = "", finish_reason: str | None = None, **fields: object) -> bytes:
    """Create one event of a streamed answer."""

    choice = {
        "index": 0,
        "delta": {
            "role": "assistant",
            "content": text,
        },
        "finish_reason": finish_reason,
    }
    chunk = {
        "id": "gen-1",
        "object": "chat.completion.chunk",
        "created": 1,
        "model": "test/model",
        "choices": [choice],
        **fields,
    }

    return f"data: {json.dumps(chunk)}\n\n".encode()


@asynccontextmanager
async def run_fake_openrouter(
    body: Sequence[bytes], status: int = 200
) -> AsyncGenerator[FakeOpenRouter]:
    """Run the server until the block ends. It closes the connection after the last part."""

    fake = FakeOpenRouter()
    content_type = "text/event-stream" if status == 200 else "application/json"

    async def respond(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = (await reader.readuntil(b"\r\n\r\n")).decode().lower()
        length = int(head.split("content-length: ")[1].split("\r\n")[0])
        fake.requests.append(json.loads(await reader.readexactly(length)))

        writer.write(f"HTTP/1.1 {status} X\r\nContent-Type: {content_type}\r\n".encode())
        writer.write(b"Connection: close\r\n\r\n")
        writer.writelines(body)
        await writer.drain()
        writer.close()

    async with await asyncio.start_server(respond, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        fake.base_url = f"http://127.0.0.1:{port}/api/v1"
        yield fake

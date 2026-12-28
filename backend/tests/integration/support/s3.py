import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager


@asynccontextmanager
async def run_broken_s3(response: bytes | None) -> AsyncGenerator[str]:
    """
    Run a server that fails every request, until the block ends.

    Args:
        response: What it sends before it closes the connection, or None to never reply.

    Yields:
        The address of the server.
    """

    async def respond(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")

        if response is None:
            await reader.read()
        else:
            writer.write(response)
            await writer.drain()

        writer.close()

    async with await asyncio.start_server(respond, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        yield f"http://127.0.0.1:{port}"

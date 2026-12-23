from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from serch.bootstrap import WebProcess, build_web
from serch.config import Settings


@asynccontextmanager
async def run_web(settings: Settings) -> AsyncGenerator[WebProcess]:
    """Start the web process without a server, and stop it when the block ends."""

    web = build_web(settings)

    async with web.app.router.lifespan_context(web.app):
        yield web

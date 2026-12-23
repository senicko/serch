from collections.abc import Awaitable, Callable
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from serch.transport.http.problems import Problem

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
"""Methods that only read data, and so are accepted from any origin."""


def create_origin_check(app_origin: str) -> Callable[[Request], Awaitable[None]]:
    """Create the dependency that refuses changes requested by another website."""

    async def block_other_origins(request: Request) -> None:
        origin = request.headers.get("Origin", app_origin)

        if request.method not in SAFE_METHODS and origin != app_origin:
            raise Problem(
                HTTPStatus.FORBIDDEN,
                "origin-not-allowed",
                "This website may not use the API",
                "Changes are accepted only from allowed origins.",
            )

    return block_other_origins


def allow_origin_to_read(app: FastAPI, app_origin: str) -> None:
    """Let a single origin read responses and send the session cookie."""

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[app_origin],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        allow_credentials=True,
    )

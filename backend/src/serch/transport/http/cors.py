from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from serch.dependencies import SettingsDep
from serch.transport.http.problems import Problem

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
"""Methods that only read data, and so are accepted from any origin."""


async def block_other_origins(request: Request, settings: SettingsDep) -> None:
    """
    Refuse changes requested by another website.

    Raises:
        Problem: The request changes data and comes from an origin that is not our app.
    """

    origin = request.headers.get("Origin", settings.app_origin)

    if request.method not in SAFE_METHODS and origin != settings.app_origin:
        raise Problem(
            HTTPStatus.FORBIDDEN,
            "origin-not-allowed",
            "This website may not use the API",
            "Changes are accepted only from allowed origins.",
        )


def allow_origin_to_read(app: FastAPI, app_origin: str) -> None:
    """Let a single origin read responses and send the session cookie."""

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[app_origin],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
        allow_credentials=True,
    )

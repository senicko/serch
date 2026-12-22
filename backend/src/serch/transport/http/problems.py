"""Error responses as RFC 9457 problem details."""

import json
from collections.abc import Sequence
from http import HTTPStatus
from typing import NotRequired, TypedDict

from flask import Flask, Response
from werkzeug.exceptions import HTTPException

CONTENT_TYPE = "application/problem+json"


class FieldError(TypedDict):
    """An invalid value. `pointer` is a JSON Pointer into the request body."""

    detail: str
    pointer: str


class ProblemDetails(TypedDict):
    """Body of an error response, as defined by RFC 9457."""

    type: str
    title: str
    status: int
    detail: NotRequired[str]
    errors: NotRequired[Sequence[FieldError]]


class Problem(Exception):
    """
    Raised by a controller to end the request with a specific problem type.

    `slug` identifies the problem to clients and must not change. `title` is the same for every
    occurrence, while `detail` explains this one.
    """

    def __init__(
        self,
        status: HTTPStatus,
        slug: str,
        title: str,
        detail: str,
        errors: Sequence[FieldError] = (),
    ) -> None:
        super().__init__(title)

        self.details = ProblemDetails(
            type=f"/problems/{slug}",
            title=title,
            status=status,
            detail=detail,
        )

        if errors:
            self.details["errors"] = errors


def register_problem_handlers(app: Flask) -> None:
    """Return every error, including unexpected ones, as problem details."""

    @app.errorhandler(Problem)
    def handle_problem(problem: Problem) -> Response:
        return Response(
            json.dumps(problem.details),
            status=problem.details["status"],
            content_type=CONTENT_TYPE,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException) -> Response:
        status = HTTPStatus(error.code or HTTPStatus.INTERNAL_SERVER_ERROR)
        details = ProblemDetails(type="about:blank", title=status.phrase, status=status)

        if error.description:
            details["detail"] = error.description

        headers = [(k, v) for k, v in error.get_headers() if k.lower() != "content-type"]

        return Response(
            json.dumps(details),
            status=status,
            headers=headers,
            content_type=CONTENT_TYPE,
        )

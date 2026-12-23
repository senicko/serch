import json
from collections.abc import Sequence
from http import HTTPStatus
from typing import NotRequired, TypedDict

from flask import Flask, Response
from werkzeug.exceptions import HTTPException

CONTENT_TYPE = "application/problem+json"


class FieldError(TypedDict):
    """An invalid value in a request body."""

    detail: str
    pointer: str
    """JSON Pointer to the value in the request body."""


class ProblemDetails(TypedDict):
    """Body of an error response, as defined by RFC 9457."""

    type: str
    title: str
    status: int
    detail: NotRequired[str]
    errors: NotRequired[Sequence[FieldError]]


class Problem(Exception):
    """Raised by a controller to end the request with a specific problem type."""

    def __init__(
        self,
        status: HTTPStatus,
        slug: str,
        title: str,
        detail: str,
        errors: Sequence[FieldError] = (),
    ) -> None:
        """
        Build the problem details to send to the client.

        Args:
            slug: Identifies the problem type to clients. Must not change.
            title: Names the problem type. The same for every occurrence.
            detail: Explains this occurrence to the user.
        """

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
        details = ProblemDetails(
            type="about:blank",
            title=status.phrase,
            status=status,
        )

        if error.description:
            details["detail"] = error.description

        headers = [(k, v) for k, v in error.get_headers() if k.lower() != "content-type"]

        return Response(
            json.dumps(details),
            status=status,
            headers=headers,
            content_type=CONTENT_TYPE,
        )

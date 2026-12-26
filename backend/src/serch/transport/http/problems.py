from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Any, NotRequired, TypedDict

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.errors import ServerErrorMiddleware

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


def format_json_pointer(location: Sequence[int | str]) -> str:
    """Return the RFC 6901 JSON Pointer of a field as a URI fragment."""
    parts = (str(part).replace("~", "~0").replace("/", "~1") for part in location)
    return "#" + "".join(f"/{part}" for part in parts)


def describe_invalid_value(error: Mapping[str, Any]) -> str:
    """Return the message of a Pydantic error, without repeating the input."""

    if error["type"] == "union_tag_invalid":
        return f"Input should be one of: {error['ctx']['expected_tags']}"

    return error["msg"]


def create_problem_response(
    details: ProblemDetails, headers: Mapping[str, str] | None = None
) -> Response:
    return JSONResponse(details, details["status"], headers, media_type=CONTENT_TYPE)


def create_http_problem_response(
    status: HTTPStatus, detail: str | None = None, headers: Mapping[str, str] | None = None
) -> Response:
    """Return an error that has no problem type of its own, only its HTTP status."""

    details = ProblemDetails(type="about:blank", title=status.phrase, status=status)
    if detail:
        details["detail"] = detail

    return create_problem_response(details, headers)


def register_problem_handlers(app: FastAPI) -> None:
    """
    Return every error, including unexpected ones, as problem details.

    Middleware added later also applies to these responses. So add CORS afterwards, or browsers
    cannot read unexpected errors.
    """

    @app.exception_handler(Problem)
    async def handle_problem(_: Request, problem: Problem) -> Response:
        return create_problem_response(problem.details)

    @app.exception_handler(RequestValidationError)
    async def handle_invalid_request(_: Request, error: RequestValidationError) -> Response:
        errors = error.errors()

        if any(item["type"] == "json_invalid" for item in errors):
            return create_http_problem_response(
                HTTPStatus.BAD_REQUEST, "The request body is not valid JSON."
            )

        problem = Problem(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            "invalid-request",
            "The request body is not valid",
            "Correct the listed fields and try again.",
            [
                FieldError(
                    detail=describe_invalid_value(item),
                    pointer=format_json_pointer(item["loc"][1:]),
                )
                for item in errors
            ],
        )

        return create_problem_response(problem.details)

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_: Request, error: HTTPException) -> Response:
        status = HTTPStatus(error.status_code)
        detail = error.detail if error.detail != status.phrase else None
        return create_http_problem_response(status, detail, error.headers)

    async def handle_unexpected_error(_: Request, __: Exception) -> Response:
        return create_http_problem_response(HTTPStatus.INTERNAL_SERVER_ERROR)

    app.add_middleware(ServerErrorMiddleware, handler=handle_unexpected_error)

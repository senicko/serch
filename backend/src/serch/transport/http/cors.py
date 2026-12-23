from http import HTTPStatus

from flask import Flask, Response, request

from serch.transport.http.problems import Problem

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
"""Methods that only read data, and so are accepted from any origin."""


def restrict_to_origin(app: Flask, app_origin: str) -> None:
    """
    Restrict browser access to a single origin.

    Adds CORS headers, with credentials, to responses for `app_origin`. Responds with 403 to
    POST, PATCH, PUT and DELETE requests from any other origin. Requests without an `Origin`
    header are allowed.
    """

    @app.before_request
    def block_other_origins() -> None:
        origin = request.headers.get("Origin", app_origin)
        if request.method not in SAFE_METHODS and origin != app_origin:
            raise Problem(
                HTTPStatus.FORBIDDEN,
                "origin-not-allowed",
                "This website may not use the API",
                "Changes are accepted only from the serch web app.",
            )

    @app.after_request
    def add_cors_headers(response: Response) -> Response:
        response.vary.add("Origin")

        if request.headers.get("Origin") == app_origin:
            response.headers["Access-Control-Allow-Origin"] = app_origin
            response.headers["Access-Control-Allow-Credentials"] = "true"

            if request.method == "OPTIONS":
                response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE"
                response.headers["Access-Control-Allow-Headers"] = "Content-Type"
                response.headers["Access-Control-Max-Age"] = "600"

        return response

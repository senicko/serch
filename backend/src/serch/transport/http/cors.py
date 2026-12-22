"""Cross-origin access control."""

from flask import Flask, Response, abort, request

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def allow_only(app: Flask, app_origin: str) -> None:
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
            abort(403, "This website may not use the API")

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

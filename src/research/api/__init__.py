from flask import Flask, abort, request
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException

from research.api.auth import auth_blueprint
from research.bootstrap import WebServices

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app(services: WebServices) -> Flask:
    app = Flask("research")

    @app.before_request
    def block_cross_site_changes() -> None:
        # Browsers say where a request came from. Other clients, such as curl, send no header.
        origin = request.headers.get("Sec-Fetch-Site", "none")
        if request.method not in SAFE_METHODS and origin not in {"same-origin", "none"}:
            abort(403, "Cross-site request blocked")

    @app.errorhandler(HTTPException)
    def error_as_json(error: HTTPException) -> ResponseReturnValue:
        return {"error": error.description}, error.code or 500

    @app.get("/health")
    def health() -> ResponseReturnValue:
        with services.pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")

        return {"status": "ok"}

    app.register_blueprint(auth_blueprint(services.auth, cookie_secure=services.cookie_secure))

    return app

from collections.abc import Callable

from flask import Flask
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException

from serch.application.auth.service import AuthService
from serch.transport.http.auth import auth_blueprint
from serch.transport.http.cors import allow_only


def create_app(auth: AuthService, app_origin: str, check_health: Callable[[], None]) -> Flask:
    """
    Create the Flask app with all routes, CORS and JSON error responses.

    `check_health` must raise an exception if a required service is unavailable.
    """

    app = Flask("serch")
    allow_only(app, app_origin)

    @app.errorhandler(HTTPException)
    def error_as_json(error: HTTPException) -> ResponseReturnValue:
        return {"error": error.description}, error.code or 500

    @app.get("/health")
    def health() -> ResponseReturnValue:
        check_health()

        return {"status": "ok"}

    app.register_blueprint(auth_blueprint(auth))

    return app

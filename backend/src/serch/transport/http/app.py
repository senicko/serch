from collections.abc import Callable

from flask import Flask
from flask.typing import ResponseReturnValue

from serch.application.auth.ports import AuthService
from serch.transport.http.auth import auth_blueprint
from serch.transport.http.cors import allow_only
from serch.transport.http.problems import register_problem_handlers


def create_app(auth: AuthService, app_origin: str, check_health: Callable[[], None]) -> Flask:
    """
    Create the Flask app with all routes, CORS and problem details for errors.

    `check_health` must raise an exception if a required service is unavailable.
    """

    app = Flask("serch")
    register_problem_handlers(app)
    allow_only(app, app_origin)

    @app.get("/health")
    def health() -> ResponseReturnValue:
        check_health()

        return {"status": "ok"}

    app.register_blueprint(auth_blueprint(auth))

    return app

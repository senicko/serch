from collections.abc import Callable

from flask import Flask
from flask.typing import ResponseReturnValue

from serch.application.auth.ports import AuthService
from serch.application.projects.ports import ProjectService
from serch.transport.http.auth import create_auth_blueprint
from serch.transport.http.cors import restrict_to_origin
from serch.transport.http.problems import register_problem_handlers
from serch.transport.http.projects import create_projects_blueprint
from serch.transport.http.session_cookie import SessionCookie


def create_app(
    auth_service: AuthService,
    project_service: ProjectService,
    app_origin: str,
    check_health: Callable[[], None],
) -> Flask:
    """
    Create the Flask app with all routes, CORS and problem details for errors.

    The session cookie is secure unless `app_origin` uses plain HTTP. `check_health` must raise an
    exception if a required service is unavailable.
    """

    app = Flask("serch")
    register_problem_handlers(app)
    restrict_to_origin(app, app_origin)
    cookie = SessionCookie(secure=app_origin.startswith("https://"))

    @app.get("/health")
    def show_health() -> ResponseReturnValue:
        check_health()

        return {"status": "ok"}

    app.register_blueprint(create_auth_blueprint(auth_service, cookie))
    app.register_blueprint(create_projects_blueprint(project_service, auth_service, cookie))

    return app

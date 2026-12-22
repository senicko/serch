from flask import Flask
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException

from serch.api.auth import auth_blueprint
from serch.api.cors import allow_only
from serch.bootstrap import WebServices


def create_app(services: WebServices) -> Flask:
    """Create the Flask app with all routes, CORS and JSON error responses."""

    app = Flask("serch")
    allow_only(app, services.app_origin)

    @app.errorhandler(HTTPException)
    def error_as_json(error: HTTPException) -> ResponseReturnValue:
        return {"error": error.description}, error.code or 500

    @app.get("/health")
    def health() -> ResponseReturnValue:
        with services.pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")

        return {"status": "ok"}

    app.register_blueprint(auth_blueprint(services.auth))

    return app

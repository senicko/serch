from http import HTTPStatus
from uuid import UUID

from flask import Blueprint, Response, g, make_response
from flask.typing import ResponseReturnValue
from pydantic import BaseModel, EmailStr, Field

from serch.application.auth.ports import AuthService
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import User
from serch.transport.http.problems import Problem
from serch.transport.http.requests import parse_body
from serch.transport.http.session_cookie import SessionCookie


class RequestLoginCodeRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    login_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


def require_current_user(auth_service: AuthService, cookie: SessionCookie) -> User:
    """
    Return the logged-in user.

    Raises:
        Problem: There is no valid session.
    """

    if "user" not in g:
        token = cookie.read()
        g.user = auth_service.find_user(token) if token else None

    if g.user is None:
        raise Problem(
            HTTPStatus.UNAUTHORIZED,
            "login-required",
            "You are not logged in",
            "Log in and try again.",
        )

    return g.user


def create_user_response(user: User, status: int) -> Response:
    return make_response({"user": {"id": str(user.id), "email": user.email}}, status)


def create_auth_blueprint(auth_service: AuthService, cookie: SessionCookie) -> Blueprint:
    """Create the `/auth` routes."""

    blueprint = Blueprint("auth", __name__, url_prefix="/auth")

    @blueprint.post("/codes")
    def request_login_code() -> ResponseReturnValue:
        body = parse_body(RequestLoginCodeRequest)

        try:
            login_id = auth_service.request_login_code(body.email)
        except TooManyLoginCodesError as error:
            raise Problem(
                HTTPStatus.TOO_MANY_REQUESTS,
                "too-many-codes",
                "Too many login codes requested",
                "Try again in an hour.",
            ) from error

        return {"login_id": str(login_id)}, 202

    @blueprint.post("/session")
    def log_in() -> ResponseReturnValue:
        body = parse_body(LoginRequest)
        session = auth_service.log_in(body.login_id, body.code)
        if session is None:
            raise Problem(
                HTTPStatus.UNAUTHORIZED,
                "invalid-code",
                "The login code is not valid",
                "The code is wrong, has expired or was already used. Request a new one.",
            )

        response = create_user_response(session.user, 201)
        cookie.set(response, session)

        return response

    @blueprint.get("/session")
    def show_session() -> ResponseReturnValue:
        return create_user_response(require_current_user(auth_service, cookie), 200)

    @blueprint.delete("/session")
    def log_out() -> ResponseReturnValue:
        if token := cookie.read():
            auth_service.log_out(token)

        response = make_response("", 204)
        cookie.delete(response)

        return response

    return blueprint

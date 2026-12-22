from http import HTTPStatus
from uuid import UUID

from flask import Blueprint, Response, g, make_response, request
from flask.typing import ResponseReturnValue
from pydantic import BaseModel, EmailStr, Field

from serch.application.auth.ports import AuthService
from serch.domain.auth.errors import TooManyCodes
from serch.domain.auth.models import User
from serch.transport.http.problems import Problem
from serch.transport.http.requests import parse_body

SESSION_COOKIE = "__Host-session"


class CodeRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    login_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


def current_user(auth: AuthService) -> User:
    """
    Return the logged-in user.

    Raises:
        Problem: There is no valid session.
    """

    if "user" not in g:
        token = request.cookies.get(SESSION_COOKIE)
        g.user = auth.find_user(token) if token else None

    if g.user is None:
        raise Problem(
            HTTPStatus.UNAUTHORIZED,
            "login-required",
            "You are not logged in",
            "Log in and try again.",
        )

    return g.user


def user_response(user: User, status: int) -> Response:
    return make_response({"user": {"id": str(user.id), "email": user.email}}, status)


def auth_blueprint(auth: AuthService) -> Blueprint:
    """Create the `/auth` routes."""

    blueprint = Blueprint("auth", __name__, url_prefix="/auth")

    @blueprint.post("/codes")
    def request_code() -> ResponseReturnValue:
        body = parse_body(CodeRequest)

        try:
            login_id = auth.request_code(body.email)
        except TooManyCodes as error:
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
        session = auth.log_in(body.login_id, body.code)
        if session is None:
            raise Problem(
                HTTPStatus.UNAUTHORIZED,
                "invalid-code",
                "The login code is not valid",
                "The code is wrong, has expired or was already used. Request a new one.",
            )

        response = user_response(session.user, 201)

        response.set_cookie(
            SESSION_COOKIE,
            session.token,
            max_age=session.lifetime,
            httponly=True,
            secure=True,
            samesite="Lax",
        )

        return response

    @blueprint.get("/session")
    def show_session() -> ResponseReturnValue:
        return user_response(current_user(auth), 200)

    @blueprint.delete("/session")
    def log_out() -> ResponseReturnValue:
        if token := request.cookies.get(SESSION_COOKIE):
            auth.log_out(token)

        response = make_response("", 204)
        response.delete_cookie(SESSION_COOKIE, httponly=True, secure=True, samesite="Lax")

        return response

    return blueprint

from collections.abc import Awaitable, Callable
from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field

from serch.application.auth.ports import AuthService
from serch.domain.auth.errors import TooManyLoginCodesError
from serch.domain.auth.models import User
from serch.transport.http.problems import Problem
from serch.transport.http.session_cookie import SessionCookie


class RequestLoginCodeRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    login_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$")


type GetCurrentUser = Callable[[Request], Awaitable[User]]
"""A dependency that returns the logged-in user and refuses requests without a valid session."""


def create_current_user_dependency(
    auth_service: AuthService, cookie: SessionCookie
) -> GetCurrentUser:
    async def get_current_user(request: Request) -> User:
        token = cookie.read(request)
        user = await auth_service.find_user(token) if token else None
        if user is None:
            raise Problem(
                HTTPStatus.UNAUTHORIZED,
                "login-required",
                "You are not logged in",
                "Log in and try again.",
            )

        return user

    return get_current_user


def format_user(user: User) -> dict[str, Any]:
    return {"id": str(user.id), "email": user.email}


def create_auth_router(
    auth_service: AuthService, cookie: SessionCookie, get_current_user: GetCurrentUser
) -> APIRouter:
    """Create the `/auth` routes."""

    router = APIRouter(prefix="/auth")

    @router.post("/codes", status_code=HTTPStatus.ACCEPTED)
    async def request_login_code(body: RequestLoginCodeRequest) -> dict[str, Any]:
        try:
            login_id = await auth_service.request_login_code(body.email)
        except TooManyLoginCodesError as error:
            raise Problem(
                HTTPStatus.TOO_MANY_REQUESTS,
                "too-many-codes",
                "Too many login codes requested",
                "Try again in an hour.",
            ) from error

        return {"login_id": str(login_id)}

    @router.post("/session", status_code=HTTPStatus.CREATED)
    async def log_in(body: LoginRequest, response: Response) -> dict[str, Any]:
        session = await auth_service.log_in(body.login_id, body.code)
        if session is None:
            raise Problem(
                HTTPStatus.UNAUTHORIZED,
                "invalid-code",
                "The login code is not valid",
                "The code is wrong, has expired or was already used. Request a new one.",
            )

        cookie.set(response, session)

        return {"user": format_user(session.user)}

    @router.get("/session")
    async def show_session(user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
        return {"user": format_user(user)}

    @router.delete("/session", status_code=HTTPStatus.NO_CONTENT)
    async def log_out(request: Request, response: Response) -> None:
        if token := cookie.read(request):
            await auth_service.log_out(token)

        cookie.delete(response)

    return router

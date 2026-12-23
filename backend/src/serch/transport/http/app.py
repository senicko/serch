from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI
from starlette.types import Lifespan

from serch.application.auth.ports import AuthService
from serch.application.projects.ports import ProjectService
from serch.transport.http.auth import create_auth_router, create_current_user_dependency
from serch.transport.http.cors import allow_origin_to_read, create_origin_check
from serch.transport.http.problems import register_problem_handlers
from serch.transport.http.projects import create_projects_router
from serch.transport.http.session_cookie import SessionCookie


def create_app(
    auth_service: AuthService,
    project_service: ProjectService,
    app_origin: str,
    check_health: Callable[[], Awaitable[None]],
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    """
    Create the FastAPI app with all routes, CORS and problem details for errors.

    The session cookie is secure unless `app_origin` uses plain HTTP. `check_health` must raise an
    exception if a required service is unavailable. `lifespan` opens and closes the resources that
    the services need.
    """

    app = FastAPI(
        openapi_url=None,
        redirect_slashes=False,
        dependencies=[Depends(create_origin_check(app_origin))],
        lifespan=lifespan,
    )

    register_problem_handlers(app)
    allow_origin_to_read(app, app_origin)
    cookie = SessionCookie(secure=app_origin.startswith("https://"))
    get_current_user = create_current_user_dependency(auth_service, cookie)

    @app.get("/health")
    async def show_health() -> dict[str, str]:
        await check_health()
        return {"status": "ok"}

    app.include_router(create_auth_router(auth_service, cookie, get_current_user))
    app.include_router(create_projects_router(project_service, get_current_user))

    return app

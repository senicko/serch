from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Response

from serch.dependencies import SettingsDep
from serch.domain.auth.models import NewSession


@dataclass(frozen=True)
class SessionCookie:
    """The cookie that holds the session token."""

    secure: bool
    """
    Whether the cookie is limited to HTTPS and to the exact host that set it.

    This must be False on `http://localhost`, where WebKit browsers refuse secure cookies.
    """

    @property
    def name(self) -> str:
        return "__Host-session" if self.secure else "session"

    def read(self, request: Request) -> str | None:
        """Return the token sent with a request."""

        return request.cookies.get(self.name)

    def set(self, response: Response, session: NewSession) -> None:
        """Store the token in the browser until the session expires."""

        response.set_cookie(
            self.name,
            session.token,
            max_age=int(session.lifetime.total_seconds()),
            httponly=True,
            secure=self.secure,
            samesite="lax",
        )

    def delete(self, response: Response) -> None:
        """Remove the token from the browser."""

        response.delete_cookie(self.name, httponly=True, secure=self.secure, samesite="lax")


async def get_session_cookie(settings: SettingsDep) -> SessionCookie:
    """Return the session cookie, which is secure unless the client uses plain HTTP."""

    return SessionCookie(secure=settings.app_origin.startswith("https://"))


SessionCookieDep = Annotated[SessionCookie, Depends(get_session_cookie)]

from dataclasses import dataclass

from flask import Response, request

from serch.domain.auth.models import NewSession


@dataclass(frozen=True)
class SessionCookie:
    """The cookie that holds the session token."""

    secure: bool
    """
    Whether the cookie is limited to HTTPS and to the exact host that set it.

    Browsers based on WebKit refuse secure cookies on `http://localhost`.
    """

    @property
    def name(self) -> str:
        return "__Host-session" if self.secure else "session"

    def read(self) -> str | None:
        """Return the token sent with the current request."""

        return request.cookies.get(self.name)

    def set(self, response: Response, session: NewSession) -> None:
        """Store the token in the browser until the session expires."""

        response.set_cookie(
            self.name,
            session.token,
            max_age=session.lifetime,
            httponly=True,
            secure=self.secure,
            samesite="Lax",
        )

    def delete(self, response: Response) -> None:
        """Remove the token from the browser."""

        response.delete_cookie(self.name, httponly=True, secure=self.secure, samesite="Lax")

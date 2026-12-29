from httpx2 import ASGITransport, AsyncClient
from starlette.types import ASGIApp


def create_client(app: ASGIApp, raise_app_exceptions: bool = True) -> AsyncClient:
    """
    Create a client that calls the app directly, without starting it, and keeps its cookies.

    Args:
        app: The app to call.
        raise_app_exceptions: Whether an unexpected error in the app fails the test instead of
            arriving as a response.
    """

    transport = ASGITransport(app=app, raise_app_exceptions=raise_app_exceptions)
    return AsyncClient(transport=transport, base_url="https://api.serch.example.com")

from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient


def create_client(app: FastAPI, raise_app_exceptions: bool = True) -> AsyncClient:
    """
    Create a client that calls the app directly and keeps its cookies. It does not run the lifespan.

    An unexpected error in the app fails the test. Without `raise_app_exceptions`, it arrives as the
    response that a real client gets.
    """

    transport = ASGITransport(app=app, raise_app_exceptions=raise_app_exceptions)
    return AsyncClient(transport=transport, base_url="https://api.serch.example.com")

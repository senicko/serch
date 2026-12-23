from fastapi import FastAPI

from serch.bootstrap import build_web
from serch.config import Settings


def create() -> FastAPI:
    """Create the FastAPI app from environment settings."""

    return build_web(Settings()).app

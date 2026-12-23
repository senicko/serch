import atexit

from flask import Flask

from serch.bootstrap import build_web
from serch.config import Settings


def create() -> Flask:
    """Create the Flask app from environment settings."""

    web = build_web(Settings())
    atexit.register(web.pool.close)

    return web.app

"""Entry point for the web process."""

from flask import Flask

from serch.bootstrap import build_web
from serch.config import Settings


def create() -> Flask:
    """Create the Flask app from environment settings."""

    return build_web(Settings()).app

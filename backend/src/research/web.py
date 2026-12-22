"""Entry point for the web process."""

from flask import Flask

from research.api import create_app
from research.bootstrap import build_web
from research.config import Settings


def create() -> Flask:
    """Create the Flask app from environment settings."""
    return create_app(build_web(Settings()))

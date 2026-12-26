from fastapi import FastAPI
from scalar_fastapi import AgentScalarConfig, add_scalar_reference

SCALAR_SCRIPT_URL = "https://cdn.jsdelivr.net/npm/@scalar/api-reference@1.89.0"
"""Script that draws the page. The version is exact, so the page changes only when we update it."""


def add_api_reference(app: FastAPI) -> None:
    """
    Serve a page at `/docs` that describes every route and can call it.

    The page sends requests straight to the API, without Scalar's proxy, telemetry, hosted client
    or AI features.
    """

    add_scalar_reference(
        app,
        route="/docs",
        scalar_js_url=SCALAR_SCRIPT_URL,
        telemetry=False,
        agent=AgentScalarConfig(disabled=True),
        hide_open_in_ai_links=True,
        hide_client_button=True,
        show_developer_tools="never",
    )

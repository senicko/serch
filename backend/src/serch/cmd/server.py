from fastapi import Depends, FastAPI

from serch.dependencies import PoolDep, load_settings
from serch.infrastructure.persistence.postgres.health import check_database
from serch.transport.http import auth, documents, projects, runs
from serch.transport.http.api_reference import add_api_reference
from serch.transport.http.cors import block_other_origins, setup_cors
from serch.transport.http.problems import register_problem_handlers

settings = load_settings()

app = FastAPI(
    title="serch API",
    openapi_url="/openapi.json" if settings.is_api_reference_enabled else None,
    docs_url=None,
    redoc_url=None,
    redirect_slashes=False,
    dependencies=[Depends(block_other_origins)],
)

register_problem_handlers(app)
setup_cors(app, settings.app_origin)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(documents.router)
app.include_router(runs.router)

if settings.is_api_reference_enabled:
    add_api_reference(app)


@app.get("/health")
async def show_health(pool: PoolDep) -> dict[str, str]:
    await check_database(pool)
    return {"status": "ok"}

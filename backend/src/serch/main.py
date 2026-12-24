from fastapi import Depends, FastAPI

from serch.dependencies import PoolDep, load_settings
from serch.infrastructure.persistence.postgres.health import check_database
from serch.transport.http import auth, projects, runs
from serch.transport.http.cors import allow_origin_to_read, block_other_origins
from serch.transport.http.problems import register_problem_handlers

app = FastAPI(
    openapi_url=None,
    redirect_slashes=False,
    dependencies=[Depends(block_other_origins)],
)

register_problem_handlers(app)
allow_origin_to_read(app, load_settings().app_origin)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(runs.router)


@app.get("/health")
async def show_health(pool: PoolDep) -> dict[str, str]:
    await check_database(pool)
    return {"status": "ok"}

import asyncio
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api import agents, bom, discovery, drift, policies, compliance, reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Production path: the schema is managed by Alembic migrations, not
    # implicit metadata creation. Running `alembic upgrade head` on startup
    # guarantees a Postgres database matches the models and gets every
    # staged schema change (e.g. PolicyResult.bom_id becoming nullable).
    # The test suite deliberately does NOT use this path: tests configure an
    # in-memory SQLite DB and call init_db() (create_all) in fixtures, so a
    # real Postgres + full Alembic run is not needed per test session.
    from alembic import command
    from alembic.config import Config

    ini_path = os.path.join(os.path.dirname(__file__), "alembic.ini")
    config = Config(ini_path)
    try:
        await asyncio.to_thread(command.upgrade, config, "head")
    except Exception as exc:
        # Fail fast: never serve traffic against a schema we can't migrate.
        raise RuntimeError(f"Alembic migration failed on startup: {exc}") from exc
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents.router)
app.include_router(bom.router)
app.include_router(discovery.router)
app.include_router(drift.router)
app.include_router(policies.router)
app.include_router(compliance.router)
app.include_router(reports.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.app_version}

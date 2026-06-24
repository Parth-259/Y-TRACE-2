"""FastAPI application factory + lifecycle."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, settings
from app.database import engine, init_db
from app.routers import (
    analysis,
    auth,
    cases,
    custody,
    field,
    pages,
    partials,
    population,
    reports,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if settings.seed_db:
        from sqlmodel import Session

        from data.seed.seed import seed_all

        with Session(engine) as session:
            seed_all(session)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Y-TRACE INDIA",
        description="Forensic genomics platform — Y-STR profiling, mixture deconvolution, "
        "population matching, chain of custody, court reports.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")

    # JSON API routers
    app.include_router(auth.router)
    app.include_router(cases.router)
    app.include_router(analysis.router)
    app.include_router(population.router)
    app.include_router(custody.router)
    app.include_router(reports.router)
    app.include_router(field.router)
    # Server-rendered UI + HTMX partials
    app.include_router(partials.router)
    app.include_router(pages.router)

    @app.get("/health", include_in_schema=False)
    def health():
        return {"status": "ok", "version": "1.0.0", "pipeline_mode": settings.pipeline_mode}

    return app


app = create_app()

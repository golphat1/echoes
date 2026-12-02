"""FastAPI application entry point.

Run with:  uvicorn app.main:app --reload --port 8001
"""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import (
    routes_auth,
    routes_charters,
    routes_commands,
    routes_dev,
    routes_memory,
    routes_playtest,
    routes_society,
    routes_time,
    routes_world,
)
from app.core.config import settings
from app.rules.errors import RuleViolation


def create_app() -> FastAPI:
    app = FastAPI(title="Echoes of Tomorrow API", version="0.6.0")

    if settings.using_dev_secret:
        logging.getLogger("uvicorn.error").warning(
            "JWT_SECRET is the development default. Set your own in .env before anyone else plays."
        )

    @app.exception_handler(RuleViolation)
    async def rule_violation_handler(_: Request, exc: RuleViolation) -> JSONResponse:
        # One error shape for every rejected action, so the client needs one parser.
        return JSONResponse(
            status_code=exc.http_status,
            content={"detail": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    @app.get("/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(routes_auth.router)
    app.include_router(routes_world.router)
    app.include_router(routes_commands.router)
    app.include_router(routes_memory.router)
    app.include_router(routes_charters.router)
    app.include_router(routes_society.router)
    app.include_router(routes_time.router)
    app.include_router(routes_playtest.router)
    if settings.enable_dev_routes:
        app.include_router(routes_dev.router)

    return app


app = create_app()

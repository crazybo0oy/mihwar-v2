"""MIHWAR – FastAPI application entry point."""
import logging

from fastapi import FastAPI, Request

from app.api.router import api_router
from app.core.config import APP_VERSION, get_settings
from app.core.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()
    docs = not settings.is_production
    app = FastAPI(
        title="MIHWAR API – محور",
        version=APP_VERSION,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    register_error_handlers(app)

    @app.middleware("http")
    async def no_store_api(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(api_router)
    if settings.frontend_dir:
        from app.web import mount_frontend

        mount_frontend(app, settings.frontend_dir)
    return app


app = create_app()

from fastapi import FastAPI
from sqlalchemy import text

from app import models  # noqa: F401  (registers all models)
from app.auth.router import router as auth_router
from app.catalogue.router import router as catalogue_router
from app.core.config import get_settings
from app.core.database import new_session
from app.core.errors import install_error_handlers


def create_app() -> FastAPI:
    docs = get_settings().api_docs_enabled
    application = FastAPI(
        title="Biblioteca familiei",
        version="0.1.0",
        docs_url="/api/docs" if docs else None,
        openapi_url="/api/openapi.json" if docs else None,
        redoc_url=None,
    )
    install_error_handlers(application)
    application.include_router(auth_router, prefix="/api")
    application.include_router(catalogue_router, prefix="/api")

    @application.get("/healthz", include_in_schema=False)
    def healthz() -> dict[str, str]:
        """Container health check. Not under /api, so nginx never exposes it."""
        with new_session() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok"}

    return application


app = create_app()

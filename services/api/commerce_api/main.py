import time
from contextlib import asynccontextmanager
from threading import BoundedSemaphore
from uuid import uuid4

from commerce_core.maintenance import gate_path
from commerce_core.telemetry import emit
from commerce_core.version import VERSION
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from commerce_api.errors import ApiError, install_error_handlers
from commerce_api.persistence.database import build_engine
from commerce_api.persistence.models import SCHEMA_REVISION
from commerce_api.routes.analysis import router as analysis_router
from commerce_api.routes.evidence import router as evidence_router
from commerce_api.routes.jobs import router as jobs_router
from commerce_api.routes.projects import router
from commerce_api.routes.workflow import router as workflow_router
from commerce_api.schemas import ErrorEnvelope
from commerce_api.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings or Settings()
        app.state.engine = build_engine(app.state.settings)
        app.state.upload_slots = BoundedSemaphore(2)
        try:
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(
        max_body_size=1024 * 1024,
        form_limits={"max_files": 1, "max_fields": 5, "max_part_size": 4096},
        title="Commerce Reel Lab API",
        version=VERSION,
        description=(
            "Private MVP: versioned manual editing, local rendering, approvals and operations. "
            "Live generation providers disabled."
        ),
        lifespan=lifespan,
    )
    install_error_handlers(app)

    @app.middleware("http")
    async def request_metadata(request: Request, call_next):
        started = time.monotonic()
        request.state.request_id = str(uuid4())
        if (
            request.method not in {"GET", "HEAD", "OPTIONS"}
            and gate_path(request.app.state.settings).exists()
        ):
            response = JSONResponse(
                status_code=503,
                content={
                    "error": {
                        "code": "MAINTENANCE",
                        "message": "Maintenance in progress; retry after completion",
                        "request_id": request.state.request_id,
                        "details": None,
                    }
                },
            )
        else:
            response = await call_next(request)
        route = request.scope.get("route")
        emit(
            "http.completed",
            request_id=request.state.request_id,
            method=request.method,
            route=getattr(route, "path", "unmatched"),
            status=response.status_code,
            latency_ms=round((time.monotonic() - started) * 1000),
        )
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/health", tags=["operations"])
    def health():
        return {"status": "ok", "version": VERSION}

    @app.get("/ready", tags=["operations"], responses={503: {"model": ErrorEnvelope}})
    def ready(request: Request):
        with Session(request.app.state.engine) as session:
            version = session.scalar(text("SELECT version_num FROM alembic_version"))
        if version != SCHEMA_REVISION:
            raise ApiError(503, "MIGRATION_REQUIRED", "Database schema is not ready")
        return {"status": "ready", "schema_revision": version, "version": VERSION}

    app.include_router(analysis_router)
    app.include_router(router)
    app.include_router(evidence_router)
    app.include_router(jobs_router)
    app.include_router(workflow_router)
    return app

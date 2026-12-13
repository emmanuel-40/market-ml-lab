"""Market ML Lab - FastAPI service.

Serves a read-only registry of research runs plus a small dashboard:

- /api/v1/runs                  list validated snapshots
- /api/v1/runs/{run_id}         candles, trades, equity, integrity check
- /api/v1/runs/{run_id}/trades  paginated trade log
- /healthz, /readyz             infrastructure probes
- /docs                         Swagger UI

Model suggests, rules decide. Research / paper trading only.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import health, legacy, runs
from app.config import APP_DIR, Settings
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.models.schemas import ErrorBody
from app.services.snapshots import SnapshotInvalid, SnapshotNotFound, SnapshotStore

STATIC_DIR = APP_DIR / "static"

DESCRIPTION = """
Research / paper-trading demo. **Model suggests, rules decide.**

A run is an immutable snapshot produced by the offline research pipeline.
The API validates the file, recomputes the headline statistics from the trade
log, and reports any disagreement between stored and computed metrics.

No real orders are placed. Not financial advice.
"""


def _error(
    request: Request, status_code: int, code: str, message: str
) -> JSONResponse:
    body = ErrorBody(
        code=code,
        message=message,
        request_id=getattr(request.state, "request_id", None),
    )
    return JSONResponse(status_code=status_code, content=body.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(SnapshotNotFound)
    async def _not_found(request: Request, exc: SnapshotNotFound) -> JSONResponse:
        return _error(
            request,
            404,
            "snapshot_not_found",
            f"Run '{exc.run_id}' was not found.",
        )

    @app.exception_handler(SnapshotInvalid)
    async def _invalid(request: Request, exc: SnapshotInvalid) -> JSONResponse:
        return _error(
            request,
            503,
            "snapshot_invalid",
            f"Run '{exc.run_id}' could not be loaded ({exc.reason}).",
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _error(
            request,
            exc.status_code,
            "http_error",
            str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        location = ".".join(str(part) for part in first.get("loc", []))
        message = f"{location}: {first.get('msg', 'invalid request')}".lstrip(": ")
        return _error(request, 422, "validation_error", message)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description=DESCRIPTION,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    app.state.settings = settings
    app.state.store = SnapshotStore(settings.snapshot_dir, settings.default_run)
    app.state.started_at = time.time()

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_methods=["GET"],
            allow_headers=["*"],
            max_age=3600,
        )

    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health.probes)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(runs.router, prefix="/api/v1")
    app.include_router(legacy.router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/v1/meta", tags=["system"], include_in_schema=True)
    def meta(request: Request) -> dict[str, object]:
        return {
            "name": settings.app_name,
            "version": settings.version,
            "env": settings.env,
            "server_time": datetime.now(timezone.utc).isoformat(),
            "snapshot_dir": str(settings.snapshot_dir),
        }

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    register_exception_handlers(app)
    return app


app = create_app()

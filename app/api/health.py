"""Health and readiness endpoints.

probes   -> /healthz, /readyz for infrastructure
router   -> /health under /api/v1 for API consumers
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import get_store
from app.config import Settings
from app.models.schemas import HealthResponse
from app.services.snapshots import SnapshotStore

probes = APIRouter(tags=["system"], include_in_schema=False)
router = APIRouter(tags=["system"])


@probes.get("/healthz")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@probes.get("/readyz")
def readiness(
    response: Response,
    store: SnapshotStore = Depends(get_store),
) -> dict[str, object]:
    ready, run_id = store.readiness()
    if not ready:
        response.status_code = 503
        return {"status": "unavailable", "default_run": run_id}
    return {"status": "ready", "default_run": run_id}


@router.get("/health", response_model=HealthResponse)
def health(
    request: Request,
    store: SnapshotStore = Depends(get_store),
) -> HealthResponse:
    settings: Settings = request.app.state.settings
    ready, default = store.readiness()
    return HealthResponse(
        status="ok" if ready else "degraded",
        version=settings.version,
        env=settings.env,
        uptime_seconds=round(time.time() - request.app.state.started_at, 2),
        snapshots=len(store.run_ids()),
        default_run=default,
    )

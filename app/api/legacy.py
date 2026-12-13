"""Deprecated pre-0.2 endpoints.

They keep older dashboards and shared links working. New code should use
/api/v1/runs.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_store, require_default_run
from app.models.schemas import SnapshotDocument, Stats, Trade
from app.services.snapshots import SnapshotStore

router = APIRouter(tags=["legacy"], deprecated=True)


@router.get("/health")
def legacy_health(
    store: SnapshotStore = Depends(get_store),
) -> dict[str, object]:
    default = store.default_run_id()
    return {
        "status": "ok" if default else "degraded",
        "demo": f"{default}.json" if default else None,
        "demo_exists": default is not None,
    }


@router.get("/summary")
def legacy_summary(
    store: SnapshotStore = Depends(get_store),
) -> dict[str, object]:
    run_id = require_default_run(store)
    document = store.get(run_id)
    return {"meta": document.meta, "stats": document.stats}


@router.get("/demo", response_model=SnapshotDocument)
def legacy_demo(
    store: SnapshotStore = Depends(get_store),
) -> SnapshotDocument:
    return store.get(require_default_run(store))


@router.get("/trades", response_model=list[Trade])
def legacy_trades(
    store: SnapshotStore = Depends(get_store),
) -> list[Trade]:
    return store.get(require_default_run(store)).trades

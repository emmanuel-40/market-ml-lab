"""Shared FastAPI dependencies."""

from __future__ import annotations

from fastapi import HTTPException, Request

from app.services.snapshots import SnapshotStore


def get_store(request: Request) -> SnapshotStore:
    return request.app.state.store


def get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def require_default_run(store: SnapshotStore) -> str:
    run_id = store.default_run_id()
    if run_id is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "No snapshot is available. Run scripts/export_demo.py or set "
                "SNAPSHOT_DIR."
            ),
        )
    return run_id

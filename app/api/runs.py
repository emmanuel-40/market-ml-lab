"""Versioned run-registry endpoints.

A "run" is one validated snapshot file. Runs are read-only: the research
pipeline writes them, the API serves them.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from starlette.responses import Response as StarletteResponse

from app.api.deps import get_store
from app.config import Settings
from app.models.schemas import (
    CandlePage,
    RunListResponse,
    SnapshotDocument,
    SnapshotSummary,
    Trade,
    TradePage,
)
from app.services.snapshots import SnapshotStore

router = APIRouter(tags=["runs"])

RunId = Path(
    ...,
    min_length=1,
    max_length=120,
    pattern=r"^[A-Za-z0-9._-]+$",
    description="Snapshot file name without the .json extension.",
)


def _conditional_response(
    request: Request, etag: str, cache_control: str
) -> StarletteResponse | None:
    candidate = request.headers.get("if-none-match")
    if candidate:
        tags = {tag.strip() for tag in candidate.split(",")}
        if etag in tags or "*" in tags:
            return StarletteResponse(
                status_code=304,
                headers={"ETag": etag, "Cache-Control": cache_control},
            )
    return None


def _set_cache_headers(
    response: Response,
    settings: Settings,
    etag: str,
    updated_at: str,
) -> None:
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = settings.cache_control
    try:
        parsed = datetime.fromisoformat(updated_at)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        response.headers["Last-Modified"] = format_datetime(parsed, usegmt=True)
    except ValueError:
        pass


@router.get("/runs", response_model=RunListResponse)
def list_runs(
    request: Request,
    store: SnapshotStore = Depends(get_store),
) -> RunListResponse:
    summaries = store.list_runs()
    default = next(
        (summary.run_id for summary in summaries if summary.is_default),
        summaries[0].run_id if summaries else None,
    )
    return RunListResponse(
        default_run=default,
        runs=summaries,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/runs/{run_id}/summary", response_model=SnapshotSummary)
def run_summary(
    request: Request,
    response: Response,
    run_id: str = RunId,
    store: SnapshotStore = Depends(get_store),
) -> SnapshotSummary | StarletteResponse:
    summary = store.summary(run_id)
    settings: Settings = request.app.state.settings
    conditional = _conditional_response(request, summary.etag, settings.cache_control)
    if conditional is not None:
        return conditional
    _set_cache_headers(response, settings, summary.etag, summary.updated_at)
    return summary


@router.get("/runs/{run_id}/trades", response_model=TradePage)
def run_trades(
    request: Request,
    response: Response,
    run_id: str = RunId,
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    result: Literal["all", "win", "loss"] = Query(
        "all", description="Filter by realised result."
    ),
    store: SnapshotStore = Depends(get_store),
) -> TradePage | StarletteResponse:
    document = store.get(run_id)
    settings: Settings = request.app.state.settings

    etag = f'{document.etag[:-1]}-{result}-{limit}-{offset}"'
    conditional = _conditional_response(request, etag, settings.cache_control)
    if conditional is not None:
        return conditional

    trades: list[Trade] = document.trades
    if result == "win":
        trades = [trade for trade in trades if trade.net_return > 0]
    elif result == "loss":
        trades = [trade for trade in trades if trade.net_return <= 0]

    total = len(trades)
    items = trades[offset : offset + limit]
    _set_cache_headers(response, settings, etag, document.updated_at)

    return TradePage(
        run_id=run_id,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
        items=items,
    )


@router.get("/runs/{run_id}/candles", response_model=CandlePage)
def run_candles(
    request: Request,
    response: Response,
    run_id: str = RunId,
    limit: int = Query(2000, ge=1, le=20000),
    offset: int = Query(0, ge=0),
    store: SnapshotStore = Depends(get_store),
) -> CandlePage | StarletteResponse:
    document = store.get(run_id)
    settings: Settings = request.app.state.settings

    etag = f'{document.etag[:-1]}-{limit}-{offset}"'
    conditional = _conditional_response(request, etag, settings.cache_control)
    if conditional is not None:
        return conditional

    total = len(document.candles)
    items = document.candles[offset : offset + limit]
    _set_cache_headers(response, settings, etag, document.updated_at)

    return CandlePage(
        run_id=run_id,
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
        items=items,
    )


@router.get("/runs/{run_id}", response_model=SnapshotDocument)
def run_detail(
    request: Request,
    response: Response,
    run_id: str = RunId,
    store: SnapshotStore = Depends(get_store),
) -> SnapshotDocument | StarletteResponse:
    document = store.get(run_id)
    settings: Settings = request.app.state.settings
    conditional = _conditional_response(request, document.etag, settings.cache_control)
    if conditional is not None:
        return conditional
    _set_cache_headers(response, settings, document.etag, document.updated_at)
    return document

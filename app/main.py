"""Market ML Lab - FastAPI demo app.

Serves:
- a JSON snapshot of the public toy strategy (precomputed by
  scripts/export_demo.py)
- a small dashboard (candlesticks, trade markers, equity curve)

The app is rule-agnostic: set DEMO_PATH to any snapshot with the same shape
(for example a private FVG snapshot generated locally).

Run:
    uvicorn app.main:app --reload
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"

DEFAULT_DEMO = APP_DIR / "data" / "demo_1h.json"
DEMO_PATH = Path(os.environ.get("DEMO_PATH", DEFAULT_DEMO))

app = FastAPI(
    title="Market ML Lab API",
    version="0.1.0",
    description=(
        "Research / paper-trading demo. Model suggests, rules decide. "
        "No real orders are placed. Not financial advice."
    ),
)


class Meta(BaseModel):
    title: str
    symbol: str
    timeframe: str
    source: str
    test_start: str
    test_end: str
    generated_at: str
    disclaimer: str
    note: str


class Stats(BaseModel):
    initial_equity: float
    final_equity: float
    total_return: float
    buy_hold_return: float
    max_drawdown: float
    trades: int
    wins: int
    losses: int
    win_rate: float
    profit_factor: float
    avg_trade_return: float
    fees_paid: float
    killed: bool
    threshold: float | None = None
    fee_rate: float
    slippage_rate: float


class Candle(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class Trade(BaseModel):
    entry_time: str
    exit_time: str
    signal_prob: float | None = None
    threshold: float | None = None
    entry_price: float
    exit_price: float
    exit_reason: str
    net_return: float
    equity_after: float


class EquityPoint(BaseModel):
    time: int
    strategy: float
    buy_hold: float


class DemoResponse(BaseModel):
    meta: Meta
    stats: Stats
    candles: list[Candle]
    trades: list[Trade]
    equity: list[EquityPoint]


class SummaryResponse(BaseModel):
    meta: Meta
    stats: Stats


@lru_cache(maxsize=4)
def load_demo(path: str) -> dict:
    file = Path(path)
    if not file.exists():
        raise HTTPException(
            status_code=503,
            detail=(
                f"Demo snapshot not found at {file}. "
                "Run: python scripts/export_demo.py"
            ),
        )
    with file.open("r", encoding="utf-8") as fh:
        return json.load(fh)


@app.get("/api/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "demo": DEMO_PATH.name,
        "demo_exists": DEMO_PATH.exists(),
    }


@app.get("/api/demo", response_model=DemoResponse, tags=["demo"])
def demo() -> dict:
    return load_demo(str(DEMO_PATH))


@app.get("/api/summary", response_model=SummaryResponse, tags=["demo"])
def summary() -> dict:
    data = load_demo(str(DEMO_PATH))
    return {"meta": data["meta"], "stats": data["stats"]}


@app.get("/api/trades", response_model=list[Trade], tags=["demo"])
def trades() -> list[dict]:
    return load_demo(str(DEMO_PATH))["trades"]


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

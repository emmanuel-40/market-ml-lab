"""Pydantic schemas and validation for snapshot files and API responses."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Meta(BaseModel):
    model_config = ConfigDict(extra="ignore")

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
    model_config = ConfigDict(extra="ignore")

    initial_equity: float = Field(gt=0)
    final_equity: float = Field(ge=0)
    total_return: float
    buy_hold_return: float
    max_drawdown: float
    trades: int = Field(ge=0)
    wins: int = Field(ge=0)
    losses: int = Field(ge=0)
    win_rate: float = Field(ge=0, le=1)
    profit_factor: float | None = None
    avg_trade_return: float
    fees_paid: float = Field(ge=0)
    killed: bool
    threshold: float | None = None
    fee_rate: float = Field(ge=0)
    slippage_rate: float = Field(ge=0)
    computed_at: str | None = None


class Candle(BaseModel):
    model_config = ConfigDict(extra="ignore")

    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0

    @model_validator(mode="after")
    def _valid_range(self) -> "Candle":
        if self.high < self.low:
            raise ValueError("high is lower than low")
        if not (self.low <= self.open <= self.high):
            raise ValueError("open is outside the low/high range")
        if not (self.low <= self.close <= self.high):
            raise ValueError("close is outside the low/high range")
        return self


class Trade(BaseModel):
    model_config = ConfigDict(extra="ignore")

    entry_time: str
    exit_time: str
    signal_prob: float | None = None
    threshold: float | None = None
    entry_price: float = Field(gt=0)
    exit_price: float = Field(gt=0)
    exit_reason: str
    net_return: float
    equity_after: float = Field(gt=0)


class EquityPoint(BaseModel):
    model_config = ConfigDict(extra="ignore")

    time: int
    strategy: float = Field(ge=0)
    buy_hold: float = Field(ge=0)


class SnapshotFile(BaseModel):
    """The on-disk contract written by scripts/export_demo.py."""

    model_config = ConfigDict(extra="ignore")

    meta: Meta
    stats: Stats
    candles: list[Candle]
    trades: list[Trade]
    equity: list[EquityPoint]

    @model_validator(mode="after")
    def _series_match(self) -> "SnapshotFile":
        if len(self.candles) != len(self.equity):
            raise ValueError(
                f"candles ({len(self.candles)}) and equity "
                f"({len(self.equity)}) must have the same length"
            )
        if any(
            current.time < previous.time
            for previous, current in zip(self.candles, self.candles[1:])
        ):
            raise ValueError("candles must be ordered by time")
        return self


class Difference(BaseModel):
    reported: float | int | None
    computed: float | int | None
    tolerance: float


class Integrity(BaseModel):
    ok: bool
    differences: dict[str, Difference] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class SnapshotDocument(BaseModel):
    """A validated, augmented snapshot returned by the API."""

    run_id: str
    meta: Meta
    stats: Stats
    reported_stats: Stats
    candles: list[Candle]
    trades: list[Trade]
    equity: list[EquityPoint]
    integrity: Integrity
    updated_at: str
    file_size: int
    etag: str


class RunSummary(BaseModel):
    run_id: str
    is_default: bool
    updated_at: str
    file_size: int
    etag: str
    integrity_ok: bool
    meta: Meta
    stats: Stats


class RunListResponse(BaseModel):
    default_run: str | None
    runs: list[RunSummary]
    generated_at: str


class SnapshotSummary(BaseModel):
    run_id: str
    meta: Meta
    stats: Stats
    reported_stats: Stats
    integrity: Integrity
    updated_at: str
    file_size: int
    etag: str


class TradePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    has_more: bool
    items: list[Trade]


class CandlePage(BaseModel):
    run_id: str
    total: int
    limit: int
    offset: int
    has_more: bool
    items: list[Candle]


class HealthResponse(BaseModel):
    status: str
    version: str
    env: str
    uptime_seconds: float
    snapshots: int
    default_run: str | None


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None

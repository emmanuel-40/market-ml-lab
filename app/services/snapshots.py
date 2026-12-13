"""Snapshot registry.

The API does not trust the metrics stored inside a snapshot. It validates the
file, then recomputes the headline statistics from the trade log and equity
curve. That means:

- a corrupted or hand-edited file cannot silently change the win rate;
- regenerating a snapshot is enough to update the dashboard, no restart needed;
- reported vs computed values are returned side by side for auditability.

Files are cached by (mtime, size). A changed file is reloaded on the next
request.
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from app.models.schemas import (
    Difference,
    Integrity,
    RunSummary,
    SnapshotDocument,
    SnapshotFile,
    SnapshotSummary,
    Stats,
)

logger = logging.getLogger("app.snapshots")


class SnapshotNotFound(Exception):
    def __init__(self, run_id: str) -> None:
        super().__init__(f"run '{run_id}' not found")
        self.run_id = run_id


class SnapshotInvalid(Exception):
    def __init__(self, run_id: str, reason: str) -> None:
        super().__init__(f"run '{run_id}' is invalid: {reason}")
        self.run_id = run_id
        self.reason = reason


@dataclass
class _CacheEntry:
    mtime_ns: int
    size: int
    document: SnapshotDocument


def _iso_utc(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def compute_stats(file: SnapshotFile) -> Stats:
    """Recompute stats from the actual series instead of trusting the file."""

    trades = file.trades
    count = len(trades)
    wins = sum(1 for trade in trades if trade.net_return > 0)
    losses = count - wins

    initial = file.stats.initial_equity
    final = file.equity[-1].strategy if file.equity else initial
    buy_hold_final = file.equity[-1].buy_hold if file.equity else initial

    peak = initial
    max_drawdown = 0.0
    for point in file.equity:
        peak = max(peak, point.strategy)
        if peak > 0:
            max_drawdown = min(max_drawdown, point.strategy / peak - 1)

    previous_equity = initial
    gross_profit = 0.0
    gross_loss = 0.0
    for trade in trades:
        pnl = trade.equity_after - previous_equity
        if pnl > 0:
            gross_profit += pnl
        elif pnl < 0:
            gross_loss += -pnl
        previous_equity = trade.equity_after

    profit_factor = (
        round(gross_profit / gross_loss, 4) if gross_loss > 0 else None
    )

    return Stats(
        initial_equity=initial,
        final_equity=final,
        total_return=final / initial - 1,
        buy_hold_return=buy_hold_final / initial - 1,
        max_drawdown=max_drawdown,
        trades=count,
        wins=wins,
        losses=losses,
        win_rate=wins / count if count else 0.0,
        profit_factor=profit_factor,
        avg_trade_return=(
            sum(trade.net_return for trade in trades) / count if count else 0.0
        ),
        fees_paid=file.stats.fees_paid,
        killed=file.stats.killed,
        threshold=file.stats.threshold,
        fee_rate=file.stats.fee_rate,
        slippage_rate=file.stats.slippage_rate,
        computed_at=datetime.now(timezone.utc).isoformat(),
    )


def _compare(
    differences: dict[str, Difference],
    name: str,
    reported: float | int | None,
    computed: float | int | None,
    tolerance: float,
) -> None:
    if reported is None or computed is None:
        if reported is not computed:
            differences[name] = Difference(
                reported=reported, computed=computed, tolerance=tolerance
            )
        return
    if abs(float(reported) - float(computed)) > tolerance:
        differences[name] = Difference(
            reported=reported, computed=computed, tolerance=tolerance
        )


def build_integrity(reported: Stats, computed: Stats) -> Integrity:
    differences: dict[str, Difference] = {}

    for name in ("trades", "wins", "losses"):
        _compare(
            differences,
            name,
            getattr(reported, name),
            getattr(computed, name),
            0,
        )

    _compare(differences, "win_rate", reported.win_rate, computed.win_rate, 5e-5)
    _compare(
        differences,
        "total_return",
        reported.total_return,
        computed.total_return,
        5e-5,
    )
    _compare(
        differences,
        "buy_hold_return",
        reported.buy_hold_return,
        computed.buy_hold_return,
        5e-5,
    )
    _compare(
        differences,
        "max_drawdown",
        reported.max_drawdown,
        computed.max_drawdown,
        5e-5,
    )
    _compare(
        differences,
        "avg_trade_return",
        reported.avg_trade_return,
        computed.avg_trade_return,
        5e-5,
    )
    _compare(
        differences,
        "profit_factor",
        reported.profit_factor,
        computed.profit_factor,
        0.01,
    )

    notes = []
    if differences:
        notes.append(
            "Stored metrics disagree with the trade log. The API serves the "
            "recomputed values and keeps the reported ones for audit."
        )

    return Integrity(ok=not differences, differences=differences, notes=notes)


class SnapshotStore:
    def __init__(self, directory: Path, default_run: str | None = None) -> None:
        self.directory = Path(directory)
        self.preferred_run = default_run
        self._cache: dict[str, _CacheEntry] = {}
        self._lock = threading.RLock()

    def _paths(self) -> dict[str, Path]:
        if not self.directory.is_dir():
            return {}
        return {
            path.stem: path
            for path in sorted(self.directory.glob("*.json"))
            if path.is_file() and not path.name.startswith(".")
        }

    def run_ids(self) -> list[str]:
        return list(self._paths())

    def default_run_id(self) -> str | None:
        paths = self._paths()
        if not paths:
            return None
        if self.preferred_run and self.preferred_run in paths:
            return self.preferred_run

        candidates: list[tuple[int, str]] = []
        for run_id, path in paths.items():
            try:
                candidates.append((path.stat().st_mtime_ns, run_id))
            except OSError:
                continue
        if not candidates:
            return None
        return max(candidates)[1]

    def _load(self, run_id: str) -> SnapshotDocument:
        path = self._paths().get(run_id)
        if path is None:
            raise SnapshotNotFound(run_id)

        try:
            stat = path.stat()
        except OSError as exc:
            raise SnapshotNotFound(run_id) from exc
        with self._lock:
            cached = self._cache.get(run_id)
            if (
                cached is not None
                and cached.mtime_ns == stat.st_mtime_ns
                and cached.size == stat.st_size
            ):
                return cached.document

            try:
                raw = json.loads(path.read_text(encoding="utf-8-sig"))
                file = SnapshotFile.model_validate(raw)
            except (OSError, json.JSONDecodeError, ValidationError) as exc:
                self._cache.pop(run_id, None)
                reason = type(exc).__name__
                logger.warning("invalid snapshot %s: %s", run_id, exc)
                raise SnapshotInvalid(run_id, reason) from exc

            computed = compute_stats(file)
            document = SnapshotDocument(
                run_id=run_id,
                meta=file.meta,
                stats=computed,
                reported_stats=file.stats,
                candles=file.candles,
                trades=file.trades,
                equity=file.equity,
                integrity=build_integrity(file.stats, computed),
                updated_at=_iso_utc(stat.st_mtime),
                file_size=stat.st_size,
                etag=f'W/"{run_id}-{stat.st_mtime_ns}-{stat.st_size}"',
            )
            self._cache[run_id] = _CacheEntry(
                mtime_ns=stat.st_mtime_ns,
                size=stat.st_size,
                document=document,
            )
            logger.info(
                "loaded snapshot %s (%d candles, %d trades)",
                run_id,
                len(file.candles),
                len(file.trades),
            )
            return document

    def summary(self, run_id: str) -> SnapshotSummary:
        document = self._load(run_id)
        return SnapshotSummary(
            run_id=document.run_id,
            meta=document.meta,
            stats=document.stats,
            reported_stats=document.reported_stats,
            integrity=document.integrity,
            updated_at=document.updated_at,
            file_size=document.file_size,
            etag=document.etag,
        )

    def get(self, run_id: str) -> SnapshotDocument:
        return self._load(run_id)

    def list_runs(self) -> list[RunSummary]:
        default = self.default_run_id()
        summaries: list[RunSummary] = []
        for run_id in self._paths():
            try:
                document = self._load(run_id)
            except (SnapshotNotFound, SnapshotInvalid):
                continue
            summaries.append(
                RunSummary(
                    run_id=run_id,
                    is_default=run_id == default,
                    updated_at=document.updated_at,
                    file_size=document.file_size,
                    etag=document.etag,
                    integrity_ok=document.integrity.ok,
                    meta=document.meta,
                    stats=document.stats,
                )
            )
        summaries.sort(key=lambda item: (not item.is_default, item.run_id))
        return summaries

    def readiness(self) -> tuple[bool, str | None]:
        default = self.default_run_id()
        if default is None:
            return False, None
        try:
            self._load(default)
            return True, default
        except (SnapshotNotFound, SnapshotInvalid):
            pass

        # The preferred/newest file is broken. Serve a valid run if one exists
        # so a single bad artifact does not take the whole demo down.
        for run_id in self._paths():
            if run_id == default:
                continue
            try:
                self._load(run_id)
                return True, run_id
            except (SnapshotNotFound, SnapshotInvalid):
                continue
        return False, default

    def invalidate(self, run_id: str | None = None) -> None:
        with self._lock:
            if run_id is None:
                self._cache.clear()
            else:
                self._cache.pop(run_id, None)

# Step 8 — Production-grade Backend

**Research / paper trading only. Not financial advice. No real orders.**

## What changed from Step 7

Step 7 proved the idea: a FastAPI service plus a dashboard. Step 8 makes the
backend behave like something a team would actually run.

| Before (v0.1) | After (v0.2) |
|---|---|
| One hard-coded JSON file | A registry of validated **runs** |
| Trusted the stats inside the file | **Recomputes** stats from the trade log |
| Restart needed to see a new snapshot | Detects file changes by mtime/size |
|`/api/demo` only | Versioned `/api/v1` + deprecated aliases |
| No cache headers | `ETag`, `304`, `Cache-Control`, gzip |
| No health checks | `/healthz`, `/readyz`, `/api/v1/health` |
| Plain errors | Consistent error envelope with request IDs |
| Unstructured logs | JSON request logs with timing |
| No pagination | Paginated trades and candles |

The public strategy is still the same toy strategy. The dashboard still shows
the same honest result: **23 trades, 26.09% win rate, -10.39%**.

![Dashboard](images/step-8-dashboard.png)

## Architecture

```text
scripts/export_demo.py
        │ writes app/data/demo_1h.json
        ▼
SnapshotStore (app/services/snapshots.py)
  ├─ discover *.json files          → run IDs
  ├─ validate with Pydantic         → reject corrupt files
  ├─ recompute stats from trades    → single source of truth
  ├─ compare stored vs computed     → integrity report
  └─ cache by (mtime, size)         → reload only when changed
        │
        ▼
FastAPI (app/main.py)
  ├─ /api/v1/runs
  ├─ /api/v1/runs/{run_id}
  ├─ /api/v1/runs/{run_id}/trades?limit&offset&result
  ├─ /api/v1/runs/{run_id}/candles?limit&offset
  ├─ /api/v1/health, /healthz, /readyz
  └─ /docs
        │
        ▼
Dashboard (app/static)
  ├─ run selector when multiple snapshots exist
  ├─ polls the run list every 30 s
  └─ re-renders when the snapshot version changes
```

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/runs` | List runs with computed stats and integrity status |
| `GET /api/v1/runs/{run_id}` | Full document: candles, trades, equity, integrity |
| `GET /api/v1/runs/{run_id}/summary` | Metadata + stats only |
| `GET /api/v1/runs/{run_id}/trades` | Paginated trade log (`limit`, `offset`, `result=win|loss`) |
| `GET /api/v1/runs/{run_id}/candles` | Paginated candles |
| `GET /api/v1/health` | Version, uptime, snapshot count, default run |
| `GET /healthz` | Liveness probe |
| `GET /readyz` | 200 only when a valid snapshot is loadable |
| `GET /docs` | Swagger UI |

Legacy aliases remain available but are deprecated: `/api/health`,
`/api/summary`, `/api/demo`, `/api/trades`.

Errors use one shape:

```json
{
  "code":  "snapshot_not_found",
  "message": "Run 'nope' was not found.",
  "request_id": "4f1c..."
}
```

## Data integrity

The API does **not** trust `stats` in the JSON. On load it recomputes:

- trades, wins, losses, win rate;
- total return and buy/hold return from the equity series;
- max drawdown from the equity curve;
- profit factor and average trade return from the trade log.

It then compares stored vs computed values with explicit tolerances and returns
an `integrity` block:

```json
{
  "ok": true,
  "differences": {},
  "notes": []
}
```

If a file is hand-edited, the API serves the recomputed numbers and flags the
disagreement. That is how the dashboard can safely show “Stats verified” or
“Stats recomputed”.

## Caching and performance

- **Precomputed snapshot** — no backtest runs inside the request.
- **In-memory cache** keyed by `(mtime_ns, size)`; a changed file reloads on the
  next request without a server restart.
- **ETag / 304** — repeat requests return no body.
- **GZip** for payloads above 1 KB.
- **`X-Process-Time-Ms`** on every response for quick local checks.

Measured locally (single worker, warm cache):

| Run | Cold load | Warm request |
|---|---:|---:|
| Public demo (2,589 candles, 23 trades) | ~190 ms | ~14 ms |
| Private snapshot (17,329 candles, 510 trades) | ~540 ms | ~43 ms |

The cold path is Pydantic validation plus JSON serialization. Warm requests are
dominated by response serialization, not research work.

## Reliability

| Concern | Handling |
|---|---|
| Corrupt snapshot | Rejected, logged, excluded from the run list (`503` if asked directly) |
| Empty registry | `/readyz` returns `503`; dashboard shows a clear message |
| Request tracing | `X-Request-ID` accepted or generated, echoed in logs and errors |
| Unknown routes | Consistent JSON error, not an HTML page |
| Crashes | Exception handler logs the trace and returns a JSON 500 |
| Browsers/CDN | CSP, `nosniff`, `DENY` framing, no-referrer, permissions policy |
| CORS | Off by default; enable with `CORS_ORIGINS` when a separate frontend exists |

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `SNAPSHOT_DIR` | `app/data` | Folder scanned for `*.json` runs |
| `DEMO_PATH` | – | Legacy single-file override |
| `DEFAULT_RUN` | newest file | Preferred run ID |
| `CACHE_TTL_SECONDS` | `60` | `Cache-Control` max-age |
| `LOG_LEVEL` | `INFO` | Log verbosity |
| `APP_ENV` | `development` | Reported by `/api/v1/health` |
| `CORS_ORIGINS` | empty | Comma-separated allowed origins |
| `DOCS_ENABLED` | `true` | Toggle `/docs` and `/openapi.json` |

Example: show a private snapshot locally without publishing it.

```powershell
$env:SNAPSHOT_DIR = "private"
uvicorn app.main:app --reload
```

## Live win-rate updates

This is the part that answers “can the dashboard change the win rate?”

- The research script writes a new snapshot.
- The store notices a different `mtime`/`size` and reloads it.
- The dashboard polls `/api/v1/runs` every 30 seconds and refetches when
  `updated_at`/`etag` changes.
- The win-rate card shows the new value and a delta, for example
  `▲ 73.91 pp vs previous load`.

Locally, that means: improve the strategy → re-run `scripts/export_demo.py` →
the open dashboard updates by itself. On Vercel the filesystem is bundled at
deploy time, so the same effect happens on the next deployment.

The win rate is always recomputed from the trade log, so it cannot drift from
the trades being displayed.

## Tests

```powershell
pytest
```

26 tests cover:

- next-candle fills, stop/target math, the conservative fill assumption, the
  kill switch, and threshold selection (synthetic candles);
- snapshot validation, tampered stats, cache invalidation, missing/invalid
  runs, default-run selection, a broken default falling back to a valid run,
  and an empty registry;
- API contracts, pagination/filtering, ETag `304`, legacy aliases, security
  headers, and the dashboard.

GitHub Actions runs the suite on every push.

## Deployment

Unchanged and still free-tier friendly:

- **Vercel Hobby** — `vercel.json` + `api/index.py`; only FastAPI and Pydantic
  are installed in the function.
- **Docker** — `Dockerfile` uses `requirements-app.txt`, runs on Railway Free
  or Cloud Run.

Because the service is read-only and stateless, there is no database, no disk
write, and no background worker to keep alive.

## Next step

The backend is only useful if the research is documented honestly. Step 9 adds a
[model card](step-9-model-card.md) with intended use, metrics, limitations, and
a reproduction guide, plus a rendered architecture diagram in the README.
Deployment can wait until the project is ready to be shared publicly.

## Honest limitations

- This is a read-only research registry, not a live trading service.
- The snapshot cache is per process. Multiple workers each hold their own copy
  (fine at this size, and free tiers usually run one).
- Free hosts cold-start; the first request after sleep is slower.
- No authentication: every exposed run is public by design. Keep private
  snapshots out of deployed directories.
- The toy strategy loses money. The engineering is the portfolio piece.

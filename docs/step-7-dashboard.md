# Step 7: FastAPI Service + Interactive Dashboard

> **Update (v0.2):** the service now exposes a versioned run registry under
> `/api/v1`, validates snapshots, recomputes metrics, and adds caching, health
> probes, and pagination. The `/api/*` endpoints described below still work as
> deprecated aliases. See [step-8-backend.md](step-8-backend.md) for the current
> architecture.

**Research / paper trading only. Not financial advice. No real orders.**

## What this step is

Steps 1 to 6 produced scripts and a standalone equity chart. Step 7 turns the same
logic into a small web product:

- a **FastAPI** backend with JSON endpoints and free Swagger docs at `/docs`;
- a **dashboard** with candlesticks, buy/sell markers, an equity curve, and the
  full trade table;
- a **frozen snapshot** so the page is fast and cheap to host.

The architectural point is the same as the rest of the project:
**the model suggests, the rules decide.**

See the current dashboard screenshot in [Step 8](step-8-backend.md).

## Architecture

```text
scripts/export_demo.py
  ├─ load train/val/test splits
  ├─ train logistic regression on train
  ├─ choose threshold on val
  ├─ simulate trades on test
  └─ write app/data/demo_1h.json
                 │
                 ▼
app/main.py (FastAPI)
  ├─ GET /api/health
  ├─ GET /api/summary
  ├─ GET /api/trades
  ├─ GET /api/demo
  └─ GET /  → app/static/index.html + app.js + styles.css
```

The browser loads `lightweight-charts` from a CDN and renders the snapshot. No
database, no background worker, no runtime file writes.

## Run it locally

```powershell
# from the repo root, with the virtual environment active
python scripts/export_demo.py          # regenerate the snapshot (optional)
uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000>. Swagger UI lives at
<http://127.0.0.1:8000/docs>.

To load a different snapshot locally, point `DEMO_PATH` at it:

```powershell
$env:DEMO_PATH = "private/demo_fvg_1h.json"
uvicorn app.main:app --reload
```

That is how the same dashboard can display a private strategy snapshot without
publishing it. The private file is gitignored, and the public deployment only
ever sees `app/data/demo_1h.json`.

## Snapshot format

`demo_1h.json` is self-contained:

```json
{
  "meta":   { "title": "...", "symbol": "BTC-USD", "timeframe": "1h", "...": "..." },
  "stats":  { "trades": 23, "wins": 6, "win_rate": 0.2609, "...": "..." },
  "candles":[ { "time": 1755993600, "open": 0, "high": 0, "low": 0, "close": 0, "volume": 0 } ],
  "trades": [ { "entry_time": "...", "exit_time": "...", "exit_reason": "close" } ],
  "equity": [ { "time": 1755993600, "strategy": 10000, "buy_hold": 10000 } ]
}
```

`time` is a Unix timestamp in seconds (UTC). Every trade needs an `exit_time`
so the chart can place exit markers; the backtest script records it.

## Demo results (public toy strategy)

| Metric | Value |
|---|---:|
| Trades | 23 |
| Wins / losses | 6 / 17 |
| Win rate | 26.09% |
| Final equity | $8,960.50 |
| Total return | -10.39% |
| Buy & hold (same period) | -35.63% |
| Profit factor | 0.26 |
| Kill switch | triggered |

This is an honest losing demo. The value is the system and the evaluation
discipline, not a profit claim.

## Free deployment

The app is stateless and serves a static snapshot, so it fits free tiers.

| Host | Card needed | Notes |
|---|---|---|
| **Vercel Hobby** | No | `vercel.json` + `api/index.py` are included; Python function + static dashboard |
| **Railway Free** | No | Deploy the included `Dockerfile` |
| **Google Cloud Run** | Yes (verification) | Best quotas, scales to zero |
| **Oracle Always Free** | Yes (verification) | Always-on VM; you manage it |

### Vercel

Install the Vercel CLI, then from the repo root:

```powershell
vercel
```

`vercel.json` routes every request to `api/index.py` and bundles `app/**`,
including the snapshot and the dashboard. `api/requirements.txt` keeps the
function small because training dependencies are not installed in the cloud.

### Railway / Cloud Run (Docker)

```powershell
docker build -t market-ml-lab .
docker run --rm -p 8000:8000 market-ml-lab
```

The container installs only `requirements-app.txt` (FastAPI, Uvicorn, Pydantic),
copies `app/`, and reads `PORT` from the host.

## Tests and CI

```powershell
pytest
```

- `tests/test_backtest_toy.py` locks the mechanics with synthetic candles:
  next-candle fills, stop/target math, the conservative fill assumption, the
  kill switch, and threshold selection.
- `tests/test_app.py` checks the API contract and the dashboard.
- `.github/workflows/ci.yml` runs the suite on every push and pull request.

The tests do not need `data/processed`; they run on a fresh clone.

## What this demonstrates

API design, serving a model artifact, precomputation for cheap hosting, an
interactive visualization layer, tests, CI, Docker, and honest reporting.

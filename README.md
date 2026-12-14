# Market ML Lab

[![CI](https://github.com/emmanuel-40/market-ml-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/emmanuel-40/market-ml-lab/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)](https://www.python.org/)

A research and paper-trading system for BTC-USD: market data → features →
model → rule engine → simulated trades → web dashboard.

**Model suggests. Rules decide.** The model provides a probability; deterministic
rules handle entries, position size, stops, targets, and the drawdown kill
switch. No real orders are placed, and nothing here is financial advice.

![Dashboard](docs/images/step-8-dashboard.png)

## What this is, and what it is not

| This project is | This project is not |
|---|---|
| A complete, reproducible ML pipeline | A profitable strategy |
| An honest evaluation with fees and slippage | A signal group or "buy" call |
| A portfolio of engineering habits | Live trading software |
| A demo of model serving + rules | A promise of returns |

The public strategy is intentionally simple (logistic regression + toy rules).
It loses money on the final test period, and the project reports that plainly.

## Results (public toy strategy, test split)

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

The lesson is the point: a near-coin-flip 1h model plus ~0.3% round-trip costs
is not an edge. The system around it is what this repo demonstrates. The full
evaluation, limitations, and metric definitions live in the
[model card](docs/step-9-model-card.md).

![Model comparison](docs/images/model-comparison.png)

## Architecture

<img src="docs/images/architecture.svg" alt="Architecture diagram" width="820" />

The offline pipeline is reproducible from raw data to a frozen snapshot. The API
is read-only: it validates the snapshot, recomputes the headline metrics from
the trade log, caches by file version, and serves the dashboard. Research never
runs inside a request.

## Backend highlights (v0.2)

- **Run registry**: every `*.json` snapshot is validated on load; corrupt files
  are rejected, never served.
- **Computed metrics**: trades, win rate, profit factor, return, and drawdown
  are recomputed from the trade log, with a stored-vs-computed integrity report.
- **Live updates**: the store reloads a changed snapshot by `(mtime, size)`, and
  the dashboard polls every 30 s, so a regenerated run updates the win rate
  without a restart.
- **Fast and cheap**: precomputed snapshots, in-memory cache, gzip, `ETag`
  `304`s, and `X-Process-Time-Ms` on every response.
- **Operable**: `/healthz`, `/readyz`, JSON logs with request IDs, consistent
  error envelopes, security headers, pagination, and deprecated legacy aliases.
- **Tested** - 26 pytest tests plus GitHub Actions CI.

## Project structure

```text
app/                    FastAPI service + static dashboard
  main.py               app factory, middleware, error handlers, /docs
  config.py             environment-driven settings
  api/                  health probes + versioned run endpoints + legacy aliases
  core/                 JSON logging, request context, security headers
  models/schemas.py     Pydantic validation for snapshots and responses
  services/snapshots.py registry, computed stats, integrity checks, cache
  static/               index.html, styles.css, app.js
  data/demo_1h.json     frozen public snapshot (committed)
api/index.py            Vercel Python entrypoint
scripts/                data download, features, training, backtest, export
docs/                   step-by-step writeups + data dictionary
tests/                  pytest suite (synthetic candles, API contract, cache)
data/                   local datasets (gitignored, reproducible)
private/                local-only experiments (gitignored)
Dockerfile              small serving image
vercel.json             free Vercel deployment config
```

## Quickstart

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# rebuild the dataset and results from scratch (optional)
python scripts/download_data.py
python scripts/make_features.py
python scripts/train_baseline.py
python scripts/train_random_forest.py
python scripts/backtest_toy.py
python scripts/export_demo.py

# run the app
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000> for the dashboard and
<http://127.0.0.1:8000/docs> for the auto-generated API docs.

To serve snapshots from a different folder:

```powershell
$env:SNAPSHOT_DIR = "C:\path\to\snapshots"
uvicorn app.main:app --reload
```

`DEFAULT_RUN` picks the preferred run when several JSON snapshots exist.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/runs` | List runs with computed stats and integrity status |
| `GET /api/v1/runs/{run_id}` | Full document: candles, trades, equity |
| `GET /api/v1/runs/{run_id}/summary` | Metadata + stats only |
| `GET /api/v1/runs/{run_id}/trades` | Paginated trades (`limit`, `offset`, `result=win\|loss`) |
| `GET /api/v1/runs/{run_id}/candles` | Paginated candles |
| `GET /api/v1/health` | Version, uptime, snapshot count, default run |
| `GET /healthz`, `GET /readyz` | Infrastructure probes |
| `GET /docs` | Swagger UI |

The pre-0.2 aliases (`/api/health`, `/api/summary`, `/api/demo`, `/api/trades`)
still work but are deprecated.

## Skills demonstrated

- **Data work**: pandas/NumPy, data download, cleaning, exploratory analysis, and feature engineering from OHLCV candles.
- **Supervised ML**: scikit-learn logistic regression and random forest, chronological train/validation/test split, and overfitting checks.
- **Evaluation**: accuracy/precision/recall/F1, confusion matrix, and paper-trading metrics (win rate, return, drawdown, profit factor) with fees/slippage.
- **Python backend**: FastAPI, Pydantic validation, versioned read-only API, ETag caching, health/readiness probes, and structured logs.
- **Engineering quality**: 26 pytest tests, GitHub Actions CI, reproducible scripts, model card, and architecture/docs.

## Limitations and next steps

- Paper trading only. No live trading and no financial advice.
- One symbol (BTC-USD), one timeframe (1h), one simple target.
- Single time split; walk-forward validation is a good next step.
- No deep learning, NLP, or Hugging Face in this project. The next project will cover those.

## Tests

```powershell
pytest
```

26 tests cover the backtest math, snapshot validation and cache invalidation,
API contracts, pagination, ETag `304`, legacy aliases, and security headers.
CI runs the same command on every push via GitHub Actions.

## Deployment

The service is stateless and serves a precomputed snapshot, so it runs on free
tiers. **Vercel Hobby** (no card) works with the included `vercel.json`; the
included `Dockerfile` works on Railway Free or Google Cloud Run. See
[docs/step-8-backend.md](docs/step-8-backend.md) for details.

**No login by design.** The demo is read-only: no accounts, no user data, no
writes, no secrets. Keep private snapshots out of the deployed data folder.
Vercel password protection is a paid feature, so a private preview means not
sharing the URL (or using a local run) until the public release.

## Documentation

- [Step 1: Data download](docs/step-1-data-download.md)
- [Step 2: Exploratory analysis](docs/step-2-eda.md)
- [Step 3: Features, target, and time split](docs/step-3-features.md)
- [Step 4: Logistic baseline](docs/step-4-baseline.md)
- [Step 5: Random forest comparison](docs/step-5-random-forest.md)
- [Step 6: Toy rule engine + paper backtest](docs/step-6-backtest.md)
- [Step 7: FastAPI service + dashboard](docs/step-7-dashboard.md)
- [Step 8: Production-grade backend](docs/step-8-backend.md)
- [Step 9: Model card](docs/step-9-model-card.md)
- [Data dictionary](docs/data-dictionary.md)

## Disclaimer

Research and paper trading only. Not financial advice. No real orders are
placed. Past simulated performance does not predict future results.

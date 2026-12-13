# Market ML Lab

[![CI](https://github.com/emmanuel-40/market-ml-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/emmanuel-40/market-ml-lab/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)](https://www.python.org/)

A research and paper-trading system for BTC-USD: market data → features →
model → rule engine → simulated trades → web dashboard.

**Model suggests. Rules decide.** The model provides a probability; deterministic
rules handle entries, position size, stops, targets, and the drawdown kill
switch. No real orders are placed, and nothing here is financial advice.

![Dashboard](docs/images/step-7-dashboard.png)

## What this is — and what it is not

| This project is | This project is not |
|---|---|
| A complete, reproducible ML pipeline | A profitable strategy |
| An honest evaluation with fees and slippage | A signal group or "buy" call |
| A portfolio of engineering habits | Live trading software |
| A demo of model serving + rules | A promise of returns |

The public strategy is intentionally simple (logistic regression + toy rules).
It loses money on the final test period, and the project reports that plainly.
The real strategy and its parameters are private.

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
is not an edge. The system around it is what this repo demonstrates.

## Pipeline

```text
yfinance ──► data/raw ──► features ──► time split ──► train ──► validate ──► test
                                                      │          │           │
                                                   learn      choose       simulate
                                                   model     threshold     trades once
                                                                             │
                                                              FastAPI + dashboard
```

## Project structure

```text
app/                 FastAPI service + static dashboard
  main.py            API endpoints, snapshot loader, Swagger docs
  static/            index.html, styles.css, app.js
  data/demo_1h.json  frozen public snapshot (committed)
api/index.py         Vercel Python entrypoint
scripts/             data download, features, training, backtest, export
docs/                step-by-step writeups + data dictionary
tests/               pytest suite (synthetic candles, API contract)
data/                local datasets (gitignored, reproducible)
private/             private strategy workspace (gitignored)
Dockerfile           small serving image
vercel.json          free Vercel deployment config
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

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Service and snapshot status |
| `GET /api/summary` | Metadata + headline statistics |
| `GET /api/trades` | Simulated trade log |
| `GET /api/demo` | Full snapshot: candles, trades, equity |
| `GET /docs` | Swagger UI |

## Tests

```powershell
pytest
```

CI runs the same command on every push via GitHub Actions.

## Deployment

The service is stateless and serves a precomputed snapshot, so it runs on free
tiers. **Vercel Hobby** (no card) works with the included `vercel.json`; the
included `Dockerfile` works on Railway Free or Google Cloud Run. See
[docs/step-7-dashboard.md](docs/step-7-dashboard.md) for details.

## Documentation

- [Step 1 — Data download](docs/step-1-data-download.md)
- [Step 2 — Exploratory analysis](docs/step-2-eda.md)
- [Step 3 — Features, target, and time split](docs/step-3-features.md)
- [Step 4 — Logistic baseline](docs/step-4-baseline.md)
- [Step 5 — Random forest comparison](docs/step-5-random-forest.md)
- [Step 6 — Toy rule engine + paper backtest](docs/step-6-backtest.md)
- [Step 7 — FastAPI service + dashboard](docs/step-7-dashboard.md)
- [Data dictionary](docs/data-dictionary.md)

## Disclaimer

Research and paper trading only. Not financial advice. No real orders are
placed. Past simulated performance does not predict future results.

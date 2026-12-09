# market-ml-lab

Research/paper-trading AI project (public portfolio demo).
- Model suggests signals; toy rule engine decides (demo rules only).
- No real strategy, no live trading, not financial advice.

![Market ML Lab](docs/images/market-ml-lab.svg)

## Structure
- ackend/ - FastAPI service (data, features, model inference, APIs)
- rontend/ - dashboard/UI (later)
- 
otebooks/ - EDA and experiments
- data/ - local datasets (gitignored)
- docs/ - architecture, model card, evaluation reports
- scripts/ - training/backtest scripts
- 	ests/ - automated tests
- .github/workflows/ - CI

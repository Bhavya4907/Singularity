# Singularity — Genesis 2.0 FinTech Track

Modular research engine, verified historical backtester, and (upcoming) C++ limit-order-book exchange simulator for **CEV × ACM SVNIT Genesis 2.0**.

## Milestone Status (Checkpoint 1 · Dec 25, 2026)
- **Week 0 (Complete)**: Stratified random sampling of `50` companies from `NIFTY 500` across `20` sectors (`seed=42`, Largest Remainder apportionment, zero manual replacements).
- **Week 1 (Complete)**: Verified Python & C++17 five-day accounting backtester (`Practice: ₹1,038.94`, `SUNPHARMA: ₹10,151.55`), adversarial tests `0, A–E`, Bug E fix, negative-cash prevention.
- **Phase 1 & Phase 2 (Complete)**:
  - Versioned OHLCV data pipeline (`research/data_pipeline/`) with missing-weekday/anomaly checks, Parquet + CSV storage, and SQLite + SHA-256 metadata.
  - Multi-symbol, arbitrary-horizon backtester (`research/backtester/`) with strict causal history slicing (`bars[:t+1]`), slippage, and portfolio accounting.
  - Reusable strategies (`FixedDayStrategy`, `SmaThresholdStrategy`, `MomentumStrategy`).
  - Circular block-bootstrap Sharpe confidence intervals (`research/statistics/bootstrap.py`), headless Matplotlib tear-sheets (`research/performance/plots.py`), and SQLite/JSON experiment tracking (`research/experiments/tracker.py`).
  - 5-tab FastAPI workbench UI (`ui/backend/app.py` + `ui/frontend/`).
- **Phase 3 (Core Complete)**: C++17 Limit Order Book & matching engine (`exchange/` with integer ticks/quantities, $O(1)$ cancel, FIFO price-time priority, CMake + standalone/GoogleTest tests, and UI Order Book Visualizer).
- **Phase 4–5 (Upcoming)**: Noise/Informed market simulator (`simulator/`), Python market-making bot (`market_maker/`), and live NSE paper trading (`paper_trading/`).

## Quick Start
```powershell
cd Y:\singularity

# 1. Run all unit, regression, statistical, data-pipeline, and anti-look-ahead tests
pytest -v

# 2. Run the Phase 2 Parquet + Bootstrap + Experiment Logging pipeline
python -m research.experiments.run_pipeline

# 3. Launch the 6-tab FastAPI workbench UI (http://127.0.0.1:8001)
python -m ui.backend.app
```

## Key Documentation
- [Checkpoint 1 Report](docs/checkpoint1_report.md)
- [Architecture](docs/architecture.md)
- [Migration Plan & Audit](docs/migration_plan.md)
- [Interfaces](docs/interfaces.md)
- [Modeling & Statistical Assumptions](docs/assumptions.md)
- [Testing Strategy](docs/testing.md)
- [Experiment Log](docs/experiment_log.md)

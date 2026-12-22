# Singularity — Genesis 2.0 FinTech Track

Modular research backtester, universe selector, and (upcoming) C++ limit-order-book exchange simulator for **CEV × ACM SVNIT Genesis 2.0**.

## Current Phase Status
- **Phase 1 (Complete)**: Audit & refactor of Week 0 + Week 1 into `singularity/`, eliminating the hardcoded 5-day limit in the research engine, decoupling strategy/accounting/metrics from `server.py`, removing Windows-only `.exe` assumptions, and enforcing anti-look-ahead and Week 0/Week 1 regression tests.
- **Phase 2 (Planned)**: Full NSE historical data ingestion + Parquet/SQLite storage, block-bootstrap Sharpe confidence intervals, and experiment tracking.
- **Phase 3–5 (Planned)**: C++17 Limit Order Book & matching engine (integer ticks/quantities, CMake + GoogleTest), Noise/Informed market simulator, Python market-making bot, and live NSE paper trading.

## Quick Start (Phase 1)
```powershell
# Run the full test suite (unit, regression, anti-look-ahead, UI API)
cd Y:\singularity
pytest -v

# Start the refactored FastAPI workbench UI
python -m ui.backend.app
```
See [docs/migration_plan.md](docs/migration_plan.md) and [docs/architecture.md](docs/architecture.md) for details.

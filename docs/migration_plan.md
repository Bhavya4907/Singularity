# Phase 1 Audit & Migration Plan

## 1. Existing Workspace Inventory & Dependency Map

| Legacy Source | Purpose | Target in `singularity/` | Action |
|---|---|---|---|
| `Y:\Singularity_Week0_Universe\ind_nifty500list.csv` | Raw NSE Indices NIFTY 500 constituent list | `data/raw/ind_nifty500list.csv` | Copy raw untouched |
| `Y:\Singularity_Week0_Universe\SUNPHARMA_raw.csv` | Raw Dec 2026 OHLCV sample for SUNPHARMA | `data/raw/SUNPHARMA_raw.csv` | Copy raw untouched |
| `Y:\Singularity_Week0_Universe\sample_universe.py` | Sector stratified sampling + Largest Remainder | `research/data_pipeline/universe.py` | Refactor into reusable library + CLI |
| `Y:\Singularity_Week0_Universe\sample_universe.cpp` | C++17 stratified sampler | Retained in legacy folder (Python canonical) | Keep legacy intact |
| `Y:\Singularity_Week0_Universe\selected_50.csv`, `sector_breakdown.csv` | Seed 42 golden output | `data/processed/selected_50.csv`, `sector_breakdown.csv` + regression baseline | Verify 0-diff parity |
| `Y:\Singularity_Week1_Lab\*` | Untouched Guide 01 practice lab (`lab_prices.csv`, `expected.txt`) | `tests/fixtures/week1_practice/` | Copy fixtures for regression tests |
| `Y:\Singularity_Week1_Submission\backtest.py` | 5-day Week 1 Python backtester (Bug E fixed) | `research/backtester/week1_compat.py` + generalized `research/backtester/` | Decouple & generalize |
| `Y:\Singularity_Week1_Submission\backtest.cpp` | 5-day Week 1 C++17 reference backtester | `research/backtester/cpp/backtest.cpp` | Build via CMake/cross-platform resolver |
| `Y:\Singularity_Week1_Submission\lab_prices.csv`, `actual.txt` | SUNPHARMA 5-day golden submission | `tests/fixtures/week1_sunpharma/` | Copy fixtures for regression tests |
| `Y:\Singularity_UI\server.py` | Monolithic FastAPI server + inline Rule B + metrics + validation | `ui/backend/app.py` (thin API layer delegating to `research/`) | Decouple logic from HTTP layer |
| `Y:\Singularity_UI\static\*` | Single-page FinTech UI | `ui/frontend/*` | Migrate cleanly; preserve live API contract |

> **Safety policy**: All four original directories (`Singularity_Week0_Universe`, `Singularity_Week1_Lab`, `Singularity_Week1_Submission`, `Singularity_UI`) remain untouched on disk during Phase 1 migration.

## 2. Audit Findings: Duplicated Logic & Platform Assumptions

1. **Strategy and metrics logic embedded in `server.py`**:
   - `_run_rule_b_preview()` (3-day SMA signal & order execution) and `_compute_metrics()` (drawdown, total return, daily deltas) lived inside `Y:\Singularity_UI\server.py`.
   - **Fix**: Extracted into `research/strategies/sma_crossover.py`, `research/backtester/engine.py`, `research/portfolio/accounting.py`, and `research/performance/metrics.py`.
2. **Hardcoded 5-day constraint (`EXPECTED_DAYS = 5`)**:
   - `backtest.py` and `backtest.cpp` enforced exactly 5 rows. That is required for Week 1 Bug E compliance, but blocks general historical backtests.
   - **Fix**: `research/backtester/data_handler.py` supports arbitrary date ranges and multiple symbols while enforcing strict monotonic `YYYY-MM-DD` date checks. Week 1 exact 5-day behavior is preserved in `research/backtester/week1_compat.py` and `research/backtester/cpp/backtest.cpp`.
3. **Windows-specific binary assumption (`backtest.exe`)**:
   - `Y:\Singularity_UI\server.py` hardcoded `WEEK1_SUB_DIR / "backtest.exe"`.
   - **Fix**: Added `research/backtester/cpp_runner.py` which resolves `SINGULARITY_CPP_BIN`, `build/week1_backtest_cpp[.exe]`, or compiles on demand with `g++`/`c++` into an OS-appropriate temporary or build binary.
4. **Duplicated CSV / accounting calculations**:
   - UTF-8 BOM stripping, positive price parsing, fee/cash/equity equations, and return calculations were repeated across `backtest.py`, `backtest.cpp`, and `server.py`.
   - **Fix**: Centralized in `research/backtester/data_handler.py`, `research/backtester/execution.py`, and `research/portfolio/accounting.py`.
5. **Toolchain audit findings (local Windows host)**:
   - Installed: `Python 3.14.2`, `pytest 9.2.0`, `numpy 2.4.6`, `pandas 3.0.3`, `pyarrow 24.0.0`, `matplotlib 3.11.0`, `fastapi 0.115.0`, `sqlite3 3.50.4`, `g++.exe 15.2.0` (`w64devkit`), `git`.
   - Not installed locally: `cmake` (not on PATH) and `pybind11`. Therefore `CMakeLists.txt` + GitHub Actions CI build C++ via CMake on runners, while local Windows execution seamlessly falls back to `g++.exe` when `cmake` is absent.

## 3. Phased Execution Roadmap

- **Phase 1 (Current)**: Audit, migration plan, modular `research/` backtester & strategy interfaces (arbitrary dates, multi-symbol), cross-platform C++ Week 1 runner, thin `ui/backend`, anti-look-ahead & regression `pytest` suite, and CI workflow.
- **Phase 2**: Full NSE data pipeline (Parquet/CSV + SQLite metadata/versioning), block-bootstrap Sharpe confidence intervals (`research/statistics/`), and experiment tracking (`research/experiments/`).
- **Phase 3**: C++17 Limit Order Book & matching engine (`exchange/`) with integer ticks/quantities, FIFO price-time priority, CMake + GoogleTest.
- **Phase 4**: Noise & Informed trader simulator (`simulator/`) and Python market-making bot (`market_maker/`).
- **Phase 5**: Live NSE paper-trading module (`paper_trading/`) and unified 10-section UI integration.

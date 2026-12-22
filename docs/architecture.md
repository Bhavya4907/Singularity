# Singularity Architecture

## Design Principles
1. **Strict Causal Separation (No Look-Ahead Bias)**: At bar index `t`, `BacktestEngine` constructs `visible_history = {sym: tuple(bars[:t+1])}` before invoking `Strategy.on_close()`. Orders decided at day `t` close execute at day `t+1` open. Pre-scheduled rules fixed before day 1 use `on_open_schedule()`.
2. **Separation of Concerns**:
   - `research/data_pipeline/`: NIFTY 500 stratified universe sampler (`universe.py`), OHLCV quality & missing-weekday validator (`validator.py`), Parquet/CSV + SQLite catalog (`storage.py`), and local/remote ingestion (`fetcher.py`).
   - `research/backtester/`: Immutable models (`models.py`), CSV/Parquet loaders & chronological splitters (`data_handler.py`), fee/slippage execution model (`execution.py`), causal engine (`engine.py`), Week 1 strict compat (`week1_compat.py`), cross-platform C++ runner (`cpp_runner.py`), and validation suite (`validation_suite.py`).
   - `research/strategies/`: Base `Strategy` interface (`base.py`), `FixedDayStrategy`, `SmaThresholdStrategy`, `MomentumStrategy`.
   - `research/portfolio/`: Cash, multi-symbol positions, fills, and mark-to-market accounting (`accounting.py`).
   - `research/performance/`: Metrics (`metrics.py`) and headless Matplotlib tear-sheet plots (`plots.py`).
   - `research/statistics/`: Circular block-bootstrap Sharpe confidence intervals (`bootstrap.py`).
   - `research/experiments/`: SQLite + JSON experiment registry (`tracker.py`) and baseline runner (`run_pipeline.py`).
   - `ui/backend/` & `ui/frontend/`: Thin FastAPI server (`app.py`) and 5-tab FinTech dashboard.
3. **Platform Portability**: No `.exe` hardcoding; C++ compiles via CMake on CI and falls back to `g++`/`c++`/`clang++` on local hosts.

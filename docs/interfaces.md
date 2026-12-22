# Module Interfaces

## 1. Data Pipeline (`research/data_pipeline/`)
- `validate_and_clean_ohlcv(raw_df, default_symbol, strict=True) -> (cleaned_df, DataQualityReport)`
- `DatasetCatalog(repo_root).register_dataset(dataset_id, cleaned_df, report, source, raw_path) -> DatasetRecord`
  - Persists immutable `v1`, `v2`, ... datasets as Parquet (`pyarrow`) + CSV under `data/processed/`, metadata in `data/metadata/catalog.db` + JSON manifest.
- `ingest_raw_csv(...)` / `ingest_multi_csv_bundle(...)` / `fetch_yahoo_ohlcv_to_raw(...)`

## 2. Strategy & Backtester (`research/strategies/`, `research/backtester/`)
- `Strategy`:
  - `declare_config() -> dict[str, Any]`
  - `required_lookback() -> int`
  - `on_open_schedule(day_index, date_str, open_bars, positions) -> dict[str, int] | None`
  - `on_close(day_index, visible_history, positions) -> (target_positions, signal_notes)`
- `BacktestEngine(execution_config).run(bars_by_symbol, strategy, initial_cash) -> BacktestResult`

## 3. Statistics & Experiment Registry (`research/statistics/`, `research/experiments/`)
- `circular_block_bootstrap_sharpe(daily_returns, n_bootstrap=2000, block_size=None, confidence_level=0.95, seed=42) -> (SharpeConfidenceInterval, samples)`
- `ExperimentTracker(repo_root).log_experiment(dataset_id, dataset_version, result, sharpe_ci, figure_paths, notes) -> ExperimentRecord`

## 4. Cross-Platform C++ Interface (`research/backtester/cpp_runner.py`)
- Resolves `SINGULARITY_CPP_BIN` -> `build/week1_backtest_cpp[.exe]` -> on-demand compile of `research/backtester/cpp/backtest.cpp` via `g++`/`c++`/`clang++`.
- Phase 3 will add the `exchange/` C++17 Limit Order Book library with `CMake` + `GoogleTest` and structured Python interface under `interfaces/`.

# Testing Strategy

## Test Suites (`tests/`)
1. **Week 0 & Week 1 Regression (`tests/regression/`)**:
   - `test_week0_preservation.py`: Verifies Seed-42 50-stock selection & 20-sector quotas match `data/processed/selected_50.csv` & `sector_breakdown.csv`, plus row-order invariance.
   - `test_week1_preservation.py`: Verifies Practice (`1038.94`), `SUNPHARMA` (`10151.55`), Practice Rule B (`993.95`), Tests `0, A–E, E2, NEG` across both Python and C++17, plus `EXPECTED_DAYS = 5` enforcement in `week1_compat.py`.
   - `test_guide02_order_book.py`: Verifies Python & C++17 `OrderBook` parity across all 8 Guide 02 cases (`main`, `empty`, `no_cross`, `fifo`, `levels`, `cancel`, `sweep`, `my_test`), $O(1)$ middle-queue cancel preserving FIFO, invariant checks, and `/api/orderbook/*` UI routes.
   - `exchange/tests/test_order_book.cpp` & `test_order_book_gtest.cpp`: Standalone C++17 and GoogleTest suites for the `singularity::exchange::OrderBook` library.
2. **Unit & Integration Tests (`tests/unit/`)**:
   - `test_general_backtester.py`: Tests 12-day OHLCV runs (`SUNPHARMA_raw.csv`), multi-symbol `ALPHA + BETA` portfolios, slippage, metrics, and refactored FastAPI endpoints.
   - `test_phase2_pipeline_and_stats.py`: Tests OHLCV validation (duplicate detection, OHLC bounds check, missing-weekday flagging), Parquet/SQLite dataset versioning & SHA-256 deduplication, `load_parquet_bars`, deterministic circular block-bootstrap Sharpe CIs, Matplotlib tear-sheet generation, SQLite `ExperimentTracker`, and Phase 2 UI endpoints (`/api/data/catalog`, `/api/analytics/run`, `/api/experiments`, `/api/figures/*`).
3. **Anti-Look-Ahead-Bias Defence (`tests/anti_bias/`)**:
   - `test_lookahead_defence.py`: Adversarial future-data injection (`*10`, `*0.05`, truncation after cutoff `T`), causal slice length verification inside `on_close`, and leak-free chronological `build/choose/test` splits.

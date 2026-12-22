# Testing Strategy

## Test Categories (`tests/`)
- `tests/regression/`: Verifies Week 0 Seed-42 50-stock universe parity (`test_week0_preservation.py`) and Week 1 Python + C++ parity for Practice (`1038.94`), SUNPHARMA (`10151.55`), Practice Rule B (`993.95`), and Validation Tests A–E (`test_week1_preservation.py`).
- `tests/unit/`: Tests arbitrary-length backtests, multi-symbol portfolios, slippage, `FixedDayStrategy`, `SmaThresholdStrategy`, `MomentumStrategy`, performance metrics, and UI FastAPI endpoints.
- `tests/anti_bias/`: Adversarial future-data injection tests verifying that mutating or truncating all prices after date `T` produces bit-for-bit identical signals, orders, fills, cash, and equity up to `T`, plus verifying causal history isolation.

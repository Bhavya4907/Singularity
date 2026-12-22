# Experiment Log

All Phase 2 experiments below were executed reproducibly via `python -m research.experiments.run_pipeline` on versioned Parquet datasets in `data/processed/` and recorded in SQLite (`data/metadata/experiments.db`) with `n_bootstrap=2000`, `block_size=3`, `confidence_level=0.95`, and `seed=42`.

| Date | Dataset (Version) | Strategy & Config | Initial Cash | Fees + Slippage | Final Equity | Sharpe (95% Circular Block-Bootstrap CI) | Notes |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-18 | `week1_practice` (`5d`) | `FixedDayStrategy(buy=2, sell=5, shares=5)` | ₹1,000.00 | `0.1%` fee, `0 bps` | **₹1,038.94** | — | Matches `expected.txt` (Python & C++) |
| 2026-12-18 | `week1_sunpharma` (`5d`) | `FixedDayStrategy(buy=1, sell=4, shares=4)` | ₹10,000.00 | `0.1%` fee, `0 bps` | **₹10,151.55** | — | Matches formula to paisa (Python & C++) |
| 2026-12-22 | `sunpharma_dec2026` (`v1`, `12d`) | `FixedDayStrategy(buy=5, sell=8, shares=4)` | ₹10,000.00 | `0.1%` fee, `0 bps` | **₹10,151.55** | `5.0715` `[-4.5826, 12.0479]` | Reproduces Week 1 inside 12d series; `n=12` CI spans 0 |
| 2026-12-22 | `sunpharma_dec2026` (`v1`, `12d`) | `SmaThresholdStrategy(window=3, shares=5)` | ₹15,000.00 | `0.1%` fee, `2 bps` | **₹15,359.99** | `5.5589` `[-4.3799, 12.7821]` | Causal 3-day SMA; `n=12` CI spans 0 |
| 2026-12-22 | `nifty_sample_pair_dec2026` (`v1`, `24 rows`, `SUNPHARMA+TECHM`) | `MomentumStrategy(lookback=3, threshold=0%, shares=5)` | ₹25,000.00 | `0.1%` fee, `2 bps` | **₹25,731.12** | `7.3720` `[-0.7272, 17.9697]` | Multi-symbol Parquet run; `n=12` CI spans 0 |

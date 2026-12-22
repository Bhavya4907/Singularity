# Experiment Log

| Date | Phase | Dataset | Strategy / Config | Key Result | Notes |
|---|---|---|---|---|---|
| 2026-12-18 | Week 0 | `ind_nifty500list.csv` | Stratified Random Sample (`seed=42, N=50`) | 50 stocks across 20 sectors | Largest Remainder apportionment; zero manual swaps |
| 2026-12-18 | Week 1 | `week1_practice/lab_prices.csv` | `FixedDayStrategy` (`cash=1000, buy=2, sell=5, shares=5, fee=0.001`) | Final Equity `1038.94`, Fees `1.06` | Matches `expected.txt` (Python & C++) |
| 2026-12-18 | Week 1 | `SUNPHARMA` (`2026-12-07..11`) | `FixedDayStrategy` (`cash=10000, buy=1, sell=4, shares=4, fee=0.001`) | Final Equity `10151.55`, Fees `15.25` | Matches calculator formula to the paisa |
| 2026-12-18 | Phase 1 | `SUNPHARMA_raw.csv` (12 days) | `SmaThresholdStrategy(window=3)` & `MomentumStrategy` | Verified multi-day execution | Removed 5-day constraint; anti-look-ahead verified |

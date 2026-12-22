# Modeling & Statistical Assumptions

1. **Execution timing & anti-look-ahead**: Close-based strategies evaluate `bars[:t+1]` after market close `t` and fill at day `t+1`'s open (orders queued on the final bar `T-1` remain unfilled). Fixed-day calendar rules specified before Day 1 trade at their scheduled open.
2. **Transaction costs & slippage**:
   - Commission: `abs(qty) * fill_price * fee_rate` (`0.001` = `0.1%` default per trade side).
   - Slippage: `slippage_bps` shifts buy fills upward by `1 + bps/10000` and sell fills downward by `1 - bps/10000`.
3. **Capital & short constraints**: Buys exceeding available cash (`cash - (qty * fill_price + fee) < -1e-9`) raise `Insufficient cash` errors; short selling unowned shares is blocked unless explicitly enabled.
4. **Annualization**: Daily returns annualize with `252` trading days (`mean * 252`, `std * sqrt(252)`), assuming zero risk-free rate unless specified. Short windows (`< 1` year) carry high estimation noise and CAGR should not be interpreted as steady-state yield.
5. **Block Bootstrap for Sharpe Ratio CI**:
   - Method: **Circular Block Bootstrap** (Politis & Romano) with `np.random.default_rng(seed)` (`seed=42`, `n_bootstrap=2000`, `confidence_level=0.95`).
   - Block length defaults to `max(2, round(n ** (1/3)))` (or explicit `block_size=3` in baseline logs) to preserve short-term serial correlation/volatility clustering.
   - Requires `n >= 4` return observations; warns explicitly whenever `n < 30` that confidence intervals are wide and non-significant.
6. **Survivorship Bias (Week 0 Universe)**: Current NIFTY 500 constituents reflect active listings today and omit delisted companies from historical windows.

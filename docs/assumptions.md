# Modeling Assumptions

1. **Execution timing**: Signals computed from day `t`'s close generate orders executed at day `t+1`'s open (or configured execution price field) to prevent look-ahead bias.
2. **Transaction costs & slippage**:
   - Commission/fee: proportional to traded notional (`abs(qty) * fill_price * fee_rate`), defaulting to `0.001` (0.1%) per trade side.
   - Slippage: configurable basis points (`slippage_bps`, defaulting to `0.0` for Week 1 compatibility and configurable for general backtests) shifting buy fills upward (`open * (1 + bps/10000)`) and sell fills downward (`open * (1 - bps/10000)`).
3. **Capital & short constraints**: Cash cannot go negative (`cash - cost - fee < -1e-9` raises `InsufficientCashError` or skips/rejects per execution policy), and short selling unowned shares is disallowed unless explicitly enabled in future phases.
4. **Week 0 Survivorship Bias**: The NIFTY 500 stratified sample reflects current index membership and omits historical delistings; multi-year historical runs must document this limitation.
5. **Annualization**: Daily return annualization uses `252` trading days per year when computing annualized return, annualized volatility, and Sharpe ratio (risk-free rate `0.0` by default unless specified).

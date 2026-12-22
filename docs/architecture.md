# Singularity Architecture

## Design Principles
1. **Strict Causal Separation (No Look-Ahead Bias)**: At bar index `t`, strategies running `on_close(t, visible_history, portfolio_view)` receive only a freshly sliced/immutable view of `bars[:t+1]` for each symbol. Orders produced at day `t` close are queued and filled at day `t+1` open. Pre-scheduled rules (such as Week 1 Fixed-Day Rule A) implement `on_open_schedule(bar_index, bar, positions)` using parameters fixed before day 1.
2. **Separation of Concerns**:
   - `research/data_pipeline/`: Universe selection (`universe.py`) and dataset validation/versioning.
   - `research/backtester/`: Data models (`models.py`), multi-symbol OHLCV loader (`data_handler.py`), execution/slippage/fee simulator (`execution.py`), causal event loop (`engine.py`), Week 1 compatibility (`week1_compat.py`), and cross-platform C++ runner (`cpp_runner.py`).
   - `research/strategies/`: Base `Strategy` contract (`base.py`), `FixedDayStrategy` (`fixed_day.py`), `SmaThresholdStrategy` (`sma_crossover.py`), and `MomentumStrategy` (`momentum.py`).
   - `research/portfolio/`: Cash, multi-symbol holdings, realized/unrealized P&L, and trade ledger (`accounting.py`).
   - `research/performance/`: Total/annualized return, annualized volatility, Sharpe ratio, max drawdown, win rate, turnover, and daily move analytics (`metrics.py`).
   - `ui/backend/`: FastAPI transport layer delegating all domain work to `research/`.
3. **Platform Portability**: No hardcoded `.exe` assumptions in Python code or tests; subprocess binary paths resolve by OS (`sys.platform`) and environment override (`SINGULARITY_CPP_BIN`).

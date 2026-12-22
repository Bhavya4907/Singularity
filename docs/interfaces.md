# Module Interfaces

## Strategy Interface (`research/strategies/base.py`)
Every strategy subclasses `Strategy` and implements:
- `name: str` and `declare_config() -> dict[str, Any]`
- `required_lookback() -> int`
- `on_open_schedule(day_index, open_bars, current_positions) -> dict[str, int]` (optional, for rules fixed before day 1)
- `on_close(day_index, visible_history, current_positions) -> dict[str, int]` (returns desired **target shares** per symbol for next day's open; `visible_history[sym]` strictly ends at `day_index`)

## Backtest Engine (`research/backtester/engine.py`)
- `BacktestEngine(execution_model=ExecutionModel(...)).run(data, strategy, initial_cash)` -> `BacktestResult`
- Produces `snapshots` (daily portfolio equity, cash, positions, daily returns), `trades` (fill records with price, fee, slippage), and `metrics` (`PerformanceMetrics`).

## Cross-Platform C++ Interface (`research/backtester/cpp_runner.py`)
- Resolves binary via `SINGULARITY_CPP_BIN` -> `build/week1_backtest_cpp[.exe]` -> auto-compiled cache binary using `g++`/`c++`.
- Phase 3 will extend `interfaces/` with a structured JSON/line protocol or `pybind11` module for the C++ Limit Order Book exchange engine.

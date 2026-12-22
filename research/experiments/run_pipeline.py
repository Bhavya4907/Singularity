"""End-to-end Phase 2 pipeline bootstrapper: ingest data, run strategies, bootstrap CI, log & plot."""

from __future__ import annotations

from pathlib import Path

from research.backtester.data_handler import load_parquet_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.data_pipeline.fetcher import ingest_multi_csv_bundle, ingest_raw_csv
from research.data_pipeline.storage import DatasetCatalog, DatasetRecord
from research.experiments.tracker import ExperimentTracker
from research.performance.plots import save_backtest_charts
from research.statistics.bootstrap import (
    circular_block_bootstrap_sharpe,
    daily_returns_from_result,
)
from research.strategies.fixed_day import FixedDayStrategy
from research.strategies.momentum import MomentumStrategy
from research.strategies.sma_crossover import SmaThresholdStrategy


def bootstrap_default_datasets(repo_root: Path) -> list[DatasetRecord]:
    """Ensure core Week 0/1 raw datasets are validated and cataloged in Parquet/SQLite."""
    raw_dir = repo_root / "data" / "raw"
    records = [
        ingest_raw_csv(
            repo_root=repo_root,
            raw_csv_path=raw_dir / "SUNPHARMA_raw.csv",
            dataset_id="sunpharma_dec2026",
            source="NSE historical via Equitypandit/StockAnalysis (raw Dec 2026)",
            default_symbol="SUNPHARMA",
        ),
        ingest_raw_csv(
            repo_root=repo_root,
            raw_csv_path=raw_dir / "TECHM_raw.csv",
            dataset_id="techm_dec2026",
            source="NSE historical via Equitypandit (raw Dec 2026)",
            default_symbol="TECHM",
        ),
        ingest_multi_csv_bundle(
            repo_root=repo_root,
            raw_csv_paths=[raw_dir / "SUNPHARMA_raw.csv", raw_dir / "TECHM_raw.csv"],
            dataset_id="nifty_sample_pair_dec2026",
            source="Combined Week 0 sampled pair (SUNPHARMA + TECHM Dec 2026)",
        ),
    ]
    return records


def run_phase2_baseline_experiments(repo_root: Path) -> list[dict]:
    """Run baseline experiments on cataloged Parquet datasets and record charts + CIs."""
    records = bootstrap_default_datasets(repo_root)
    catalog = DatasetCatalog(repo_root)
    tracker = ExperimentTracker(repo_root)
    figures_dir = repo_root / "reports" / "figures"

    sun_ds = catalog.get_dataset("sunpharma_dec2026")
    pair_ds = catalog.get_dataset("nifty_sample_pair_dec2026")

    sun_bars = load_parquet_bars(repo_root / sun_ds.parquet_path)
    pair_bars = load_parquet_bars(repo_root / pair_ds.parquet_path)

    runs = [
        (
            sun_ds,
            sun_bars,
            FixedDayStrategy(symbol="SUNPHARMA", buy_day=5, sell_day=8, shares=4),
            10_000.0,
            ExecutionConfig(fee_rate=0.001, slippage_bps=0.0),
            "Week 1 SUNPHARMA Dec 7-11 equivalent inside 12-day history",
        ),
        (
            sun_ds,
            sun_bars,
            SmaThresholdStrategy(symbols=["SUNPHARMA"], window=3, target_shares=5),
            15_000.0,
            ExecutionConfig(fee_rate=0.001, slippage_bps=2.0),
            "SUNPHARMA 3-day SMA causal threshold with 2 bps slippage",
        ),
        (
            pair_ds,
            pair_bars,
            MomentumStrategy(symbols=["SUNPHARMA", "TECHM"], lookback=3, threshold_pct=0.0, target_shares=5),
            25_000.0,
            ExecutionConfig(fee_rate=0.001, slippage_bps=2.0),
            "Multi-symbol Week 0 pair (SUNPHARMA + TECHM) 3-day momentum",
        ),
    ]

    logged = []
    for ds, bars, strat, cash, exec_cfg, note in runs:
        res = BacktestEngine(exec_cfg).run(bars, strat, initial_cash=cash)
        rets = daily_returns_from_result(res)
        ci, samples = circular_block_bootstrap_sharpe(
            rets, n_bootstrap=2000, block_size=3, confidence_level=0.95, seed=42, return_samples=True
        )
        prefix = f"{ds.dataset_id}_v{ds.version}_{strat.name}"
        figs = save_backtest_charts(res, figures_dir, prefix=prefix, sharpe_samples=samples, sharpe_ci=ci)
        exp = tracker.log_experiment(
            dataset_id=ds.dataset_id,
            dataset_version=ds.version,
            result=res,
            sharpe_ci=ci,
            figure_paths=figs,
            notes=note,
        )
        logged.append(
            {
                "experiment_id": exp.experiment_id,
                "dataset_id": ds.dataset_id,
                "strategy": strat.name,
                "final_equity": res.metrics["final_equity"],
                "sharpe": ci.point_estimate,
                "sharpe_ci": [ci.lower_bound, ci.upper_bound],
            }
        )
    return logged


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    summary = run_phase2_baseline_experiments(root)
    for item in summary:
        print(item)

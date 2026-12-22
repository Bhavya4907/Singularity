"""Unit and integration tests for Phase 2 data pipeline, Parquet store, bootstrap CI, and UI."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from research.backtester.data_handler import load_parquet_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.data_pipeline.fetcher import ingest_raw_csv
from research.data_pipeline.storage import DatasetCatalog
from research.data_pipeline.validator import validate_and_clean_ohlcv
from research.experiments.tracker import ExperimentTracker
from research.performance.plots import save_backtest_charts
from research.statistics.bootstrap import circular_block_bootstrap_sharpe
from research.strategies.sma_crossover import SmaThresholdStrategy
from ui.backend.app import app


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_ohlcv_validator_detects_missing_weekdays_and_bad_ohlc() -> None:
    # Skip Wednesday 2026-12-09 to verify missing-weekday detection.
    df = pd.DataFrame(
        [
            {"date": "2026-12-07", "ticker": "TEST", "open": 100, "high": 105, "low": 99, "close": 103, "volume": 1000},
            {"date": "2026-12-08", "ticker": "TEST", "open": 103, "high": 106, "low": 101, "close": 104, "volume": 1100},
            {"date": "2026-12-10", "ticker": "TEST", "open": 104, "high": 108, "low": 103, "close": 107, "volume": 1200},
        ]
    )
    cleaned, report = validate_and_clean_ohlcv(df)
    assert len(cleaned) == 3
    assert report.missing_weekdays_by_symbol == {"TEST": ["2026-12-09"]}

    bad_ohlc = df.copy()
    bad_ohlc.loc[0, "high"] = 90.0  # high < open/close
    with pytest.raises(ValueError, match="Inconsistent OHLC bounds"):
        validate_and_clean_ohlcv(bad_ohlc, strict=True)


def test_dataset_catalog_versioning_and_parquet_roundtrip(tmp_path: Path) -> None:
    raw_dir = tmp_path / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = raw_dir / "SYN_raw.csv"
    raw_csv.write_text(
        "date,ticker,open,high,low,close,volume\n"
        "2026-12-01,SYN,100,104,99,102,5000\n"
        "2026-12-02,SYN,102,106,101,105,5200\n"
        "2026-12-03,SYN,105,107,103,104,4800\n"
        "2026-12-04,SYN,104,109,104,108,6100\n"
        "2026-12-07,SYN,108,112,107,111,7000\n",
        encoding="utf-8",
    )

    rec1 = ingest_raw_csv(tmp_path, raw_csv, dataset_id="syn_test", source="unit_test")
    assert rec1.version == 1
    assert (tmp_path / rec1.parquet_path).is_file()
    assert (tmp_path / rec1.csv_path).is_file()

    # Re-ingesting identical data reuses v1 instead of creating duplicate version.
    rec1_dup = ingest_raw_csv(tmp_path, raw_csv, dataset_id="syn_test", source="unit_test")
    assert rec1_dup.version == 1
    assert rec1_dup.sha256 == rec1.sha256

    # Adding a new trading day creates v2.
    with raw_csv.open("a", encoding="utf-8") as handle:
        handle.write("2026-12-08,SYN,111,115,110,114,7500\n")
    rec2 = ingest_raw_csv(tmp_path, raw_csv, dataset_id="syn_test", source="unit_test")
    assert rec2.version == 2
    assert len(DatasetCatalog(tmp_path).list_datasets()) == 2

    bars = load_parquet_bars(tmp_path / rec2.parquet_path)
    assert len(bars["SYN"]) == 6
    assert bars["SYN"][-1].close_price == 114.0


def test_circular_block_bootstrap_sharpe_reproducible() -> None:
    rng = np.random.default_rng(7)
    returns = rng.normal(loc=0.0012, scale=0.01, size=120)

    ci1, samples1 = circular_block_bootstrap_sharpe(
        returns, n_bootstrap=500, block_size=5, confidence_level=0.95, seed=42, return_samples=True
    )
    ci2, samples2 = circular_block_bootstrap_sharpe(
        returns, n_bootstrap=500, block_size=5, confidence_level=0.95, seed=42, return_samples=True
    )
    assert ci1 == ci2
    assert samples1 is not None and samples2 is not None
    assert np.array_equal(samples1, samples2)
    assert ci1.lower_bound < ci1.point_estimate < ci1.upper_bound
    assert ci1.method == "circular_block_bootstrap"

    with pytest.raises(ValueError, match="at least 4"):
        circular_block_bootstrap_sharpe([0.01, -0.01, 0.02])


def test_experiment_tracker_and_matplotlib_plots(tmp_path: Path) -> None:
    raw_src = REPO_ROOT / "data" / "raw" / "SUNPHARMA_raw.csv"
    rec = ingest_raw_csv(tmp_path, raw_src, dataset_id="sun", source="test", default_symbol="SUNPHARMA")
    bars = load_parquet_bars(tmp_path / rec.parquet_path)
    res = BacktestEngine(ExecutionConfig(fee_rate=0.001)).run(
        bars, SmaThresholdStrategy(symbols=["SUNPHARMA"], window=3, target_shares=4), initial_cash=15_000.0
    )

    ci, samples = circular_block_bootstrap_sharpe(
        [0.0, 0.004, -0.002, 0.005, 0.001, -0.003, 0.006, 0.002],
        n_bootstrap=200,
        block_size=2,
        seed=42,
        return_samples=True,
    )
    figs = save_backtest_charts(res, tmp_path / "reports" / "figures", prefix="test_sun", sharpe_samples=samples, sharpe_ci=ci)
    assert len(figs) == 1 and figs[0].is_file() and figs[0].stat().st_size > 10_000

    tracker = ExperimentTracker(tmp_path)
    logged = tracker.log_experiment("sun", rec.version, res, sharpe_ci=ci, figure_paths=figs, notes="unit test")
    listed = tracker.list_experiments()
    assert len(listed) == 1
    assert listed[0].experiment_id == logged.experiment_id
    assert listed[0].sharpe_ci is not None


def test_phase2_ui_analytics_and_catalog_endpoints() -> None:
    client = TestClient(app)

    cat = client.get("/api/data/catalog")
    assert cat.status_code == 200
    assert any(d["dataset_id"] == "sunpharma_dec2026" for d in cat.json()["datasets"])

    an = client.post(
        "/api/analytics/run",
        json={
            "dataset_id": "sunpharma_dec2026",
            "strategy": "sma",
            "starting_cash": 15000.0,
            "target_shares": 5,
            "window": 3,
            "slippage_bps": 2.0,
            "n_bootstrap": 300,
            "block_size": 3,
            "seed": 42,
            "log_experiment": False,
        },
    )
    assert an.status_code == 200
    body = an.json()
    assert "sharpe_ci" in body and body["sharpe_ci"]["seed"] == 42
    assert body["figure_url"].startswith("/api/figures/")

    fig_resp = client.get(body["figure_url"])
    assert fig_resp.status_code == 200
    assert fig_resp.headers["content-type"] == "image/png"

    exps = client.get("/api/experiments")
    assert exps.status_code == 200
    assert len(exps.json()["experiments"]) >= 1

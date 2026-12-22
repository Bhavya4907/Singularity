"""Thin FastAPI transport layer delegating all domain logic to singularity.research."""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from exchange.cpp_runner import run_cpp_guide02
from exchange.python_book import run_guide02_lines
from research.backtester.cpp_runner import run_cpp_week1
from research.backtester.data_handler import load_csv_bars, load_parquet_bars
from research.backtester.engine import BacktestEngine
from research.backtester.execution import ExecutionConfig
from research.backtester.validation_suite import run_week1_validation_suite
from research.backtester.week1_compat import format_week1_lines
from research.data_pipeline.storage import DatasetCatalog
from research.data_pipeline.universe import load_constituents, stratified_sample
from research.experiments.run_pipeline import bootstrap_default_datasets
from research.experiments.tracker import ExperimentTracker
from research.performance.plots import save_backtest_charts
from research.statistics.bootstrap import (
    circular_block_bootstrap_sharpe,
    daily_returns_from_result,
)
from research.strategies.fixed_day import FixedDayStrategy
from research.strategies.momentum import MomentumStrategy
from research.strategies.sma_crossover import SmaThresholdStrategy


REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
FRONTEND_DIR = REPO_ROOT / "ui" / "frontend"
FIGURES_DIR = REPO_ROOT / "reports" / "figures"

app = FastAPI(title="Singularity · Genesis 2.0 Workbench", version="0.3.0")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


class BacktestRequest(BaseModel):
    """Input payload for running strategies via the modular research engine."""

    dataset: str = Field(
        default="sunpharma", pattern="^(sunpharma|sunpharma_raw|practice|custom)$"
    )
    custom_csv: str | None = None
    engine: str = Field(default="both", pattern="^(python|cpp|both)$")
    rule_mode: str = Field(default="rule_a", pattern="^(rule_a|rule_b|momentum)$")
    starting_cash: float = 10000.0
    buy_day: int = 1
    sell_day: int = 4
    shares: int = 4
    fee_rate: float = 0.001
    slippage_bps: float = 0.0
    target_shares: int = 5
    window: int = 3
    threshold_pct: float = 0.0


class AnalyticsRequest(BaseModel):
    """Input payload for running a Phase 2 cataloged dataset experiment with Sharpe CI."""

    dataset_id: str = "sunpharma_dec2026"
    strategy: str = Field(default="sma", pattern="^(fixed_day|sma|momentum)$")
    starting_cash: float = 15000.0
    target_shares: int = 5
    window: int = 3
    threshold_pct: float = 0.0
    buy_day: int = 2
    sell_day: int = 10
    fee_rate: float = 0.001
    slippage_bps: float = 2.0
    n_bootstrap: int = Field(default=1000, ge=100, le=5000)
    block_size: int = Field(default=3, ge=1, le=60)
    seed: int = 42
    log_experiment: bool = True


class SampleRequest(BaseModel):
    """Input payload for running NIFTY 500 stratified sampling."""

    seed: int = 42
    sample_size: int = Field(default=50, ge=1, le=500)


class OrderBookRequest(BaseModel):
    """Input payload for running the Guide 02 Limit Order Book matching engine."""

    orders_text: str
    preset_id: str | None = None


def _read_text(path: Path) -> str:
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Missing file: {path.name}")
    return path.read_text(encoding="utf-8-sig")


def _resolve_dataset_csv(req: BacktestRequest, tmp_path: Path) -> Path:
    if req.dataset == "sunpharma":
        return FIXTURES_DIR / "week1_sunpharma" / "lab_prices.csv"
    if req.dataset == "sunpharma_raw":
        return DATA_DIR / "raw" / "SUNPHARMA_raw.csv"
    if req.dataset == "practice":
        return FIXTURES_DIR / "week1_practice" / "lab_prices.csv"
    if not req.custom_csv or not req.custom_csv.strip():
        raise HTTPException(status_code=400, detail="Custom CSV text is empty")
    custom_path = tmp_path / "custom.csv"
    custom_path.write_text(req.custom_csv, encoding="utf-8")
    return custom_path


def _ensure_catalog() -> DatasetCatalog:
    catalog = DatasetCatalog(REPO_ROOT)
    if not catalog.list_datasets():
        bootstrap_default_datasets(REPO_ROOT)
    return catalog


@app.get("/")
def serve_home() -> FileResponse:
    """Serve the frontend SPA."""
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/figures/{filename}")
def serve_figure(filename: str) -> FileResponse:
    """Serve generated Matplotlib tear-sheet PNGs safely."""
    safe_name = Path(filename).name
    if not safe_name.endswith(".png"):
        raise HTTPException(status_code=400, detail="Only PNG figures are served")
    target = (FIGURES_DIR / safe_name).resolve()
    if not target.is_file() or target.parent != FIGURES_DIR.resolve():
        raise HTTPException(status_code=404, detail="Figure not found")
    return FileResponse(target, media_type="image/png")


@app.get("/api/datasets")
def list_datasets() -> dict[str, Any]:
    """Return preset datasets for the UI."""
    return {
        "datasets": {
            "sunpharma": {
                "label": "SUNPHARMA (5 Days · Dec 7–11, 2026)",
                "csv": _read_text(FIXTURES_DIR / "week1_sunpharma" / "lab_prices.csv"),
                "defaults": {
                    "starting_cash": 10000.0,
                    "buy_day": 1,
                    "sell_day": 4,
                    "shares": 4,
                    "fee_rate": 0.001,
                },
            },
            "sunpharma_raw": {
                "label": "SUNPHARMA Raw (12 Days · Dec 1–16, 2026)",
                "csv": _read_text(DATA_DIR / "raw" / "SUNPHARMA_raw.csv"),
                "defaults": {
                    "starting_cash": 15000.0,
                    "buy_day": 2,
                    "sell_day": 10,
                    "shares": 5,
                    "fee_rate": 0.001,
                },
            },
            "practice": {
                "label": "Practice Lab (5 Days · Jan 5–9, 2026)",
                "csv": _read_text(FIXTURES_DIR / "week1_practice" / "lab_prices.csv"),
                "defaults": {
                    "starting_cash": 1000.0,
                    "buy_day": 2,
                    "sell_day": 5,
                    "shares": 5,
                    "fee_rate": 0.001,
                },
            },
        }
    }


@app.get("/api/data/catalog")
def get_data_catalog() -> dict[str, Any]:
    """Return all versioned Parquet/CSV datasets and quality reports."""
    catalog = _ensure_catalog()
    items = catalog.list_datasets()
    return {
        "datasets": [
            {
                "dataset_id": d.dataset_id,
                "version": d.version,
                "symbols": d.symbols,
                "source": d.source,
                "retrieved_at_utc": d.retrieved_at_utc,
                "start_date": d.start_date,
                "end_date": d.end_date,
                "row_count": d.row_count,
                "parquet_path": d.parquet_path,
                "csv_path": d.csv_path,
                "sha256": d.sha256,
                "quality_report": d.quality_report,
            }
            for d in items
        ]
    }


@app.post("/api/data/refresh")
def refresh_data_catalog() -> dict[str, Any]:
    """Re-run validation & Parquet registration across raw datasets."""
    records = bootstrap_default_datasets(REPO_ROOT)
    return {
        "registered_count": len(records),
        "dataset_ids": [f"{r.dataset_id}_v{r.version}" for r in records],
    }


@app.post("/api/backtest")
def execute_backtest(req: BacktestRequest) -> dict[str, Any]:
    """Run any configured strategy through the modular BacktestEngine."""
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = _resolve_dataset_csv(req, Path(tmpdir))
        try:
            bars_by_symbol = load_csv_bars(csv_path, default_symbol="ASSET")
        except (FileNotFoundError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        primary_sym = sorted(bars_by_symbol.keys())[0]
        bars = bars_by_symbol[primary_sym]

        try:
            if req.rule_mode == "rule_a":
                strategy = FixedDayStrategy(
                    symbol=primary_sym,
                    buy_day=req.buy_day,
                    sell_day=req.sell_day,
                    shares=req.shares,
                )
            elif req.rule_mode == "rule_b":
                strategy = SmaThresholdStrategy(
                    symbols=[primary_sym],
                    window=req.window,
                    target_shares=req.target_shares,
                )
            else:
                strategy = MomentumStrategy(
                    symbols=[primary_sym],
                    lookback=req.window,
                    threshold_pct=req.threshold_pct,
                    target_shares=req.target_shares,
                )

            exec_cfg = ExecutionConfig(
                fee_rate=req.fee_rate,
                slippage_bps=req.slippage_bps,
                execution_price="open",
                allow_negative_cash=False,
                allow_short=False,
            )
            result = BacktestEngine(exec_cfg).run(
                bars_by_symbol={primary_sym: bars},
                strategy=strategy,
                initial_cash=req.starting_cash,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        can_run_cpp = (
            req.rule_mode == "rule_a"
            and len(bars) == 5
            and req.slippage_bps == 0.0
            and req.engine in ("cpp", "both")
            and req.dataset in ("sunpharma", "practice", "custom")
            and req.sell_day <= 5
        )

        lines = format_week1_lines(result)
        parity_verified: bool | None = None
        if can_run_cpp:
            rc, cpp_lines, cpp_err = run_cpp_week1(
                csv_path,
                req.starting_cash,
                req.buy_day,
                req.sell_day,
                req.shares,
                req.fee_rate,
            )
            if rc != 0:
                raise HTTPException(status_code=400, detail=cpp_err or "C++ runner failed")
            parity_verified = cpp_lines == lines
            if req.engine == "cpp":
                lines = cpp_lines

        formula_equity = None
        if req.rule_mode == "rule_a" and req.sell_day <= len(bars) and req.slippage_bps == 0.0:
            buy_open = bars[req.buy_day - 1].open_price
            sell_open = bars[req.sell_day - 1].open_price
            formula_equity = round(
                req.starting_cash
                + req.shares * (sell_open - buy_open)
                - req.fee_rate * req.shares * (buy_open + sell_open),
                2,
            )

        fills_by_date: dict[str, tuple[int, float]] = {}
        for f in result.trades:
            if f.symbol == primary_sym:
                q0, fee0 = fills_by_date.get(f.date_str, (0, 0.0))
                fills_by_date[f.date_str] = (q0 + f.quantity, fee0 + f.fee)

        rows = []
        for bar, snap in zip(bars, result.snapshots):
            trade_qty, fee = fills_by_date.get(snap.date_str, (0, 0.0))
            sim = snap.stock_returns_pct.get(primary_sym)
            log_ret = snap.stock_log_returns_pct.get(primary_sym)
            rows.append(
                {
                    "date": snap.date_str,
                    "open": bar.open_price,
                    "close": bar.close_price,
                    "trade": trade_qty,
                    "shares": snap.positions[primary_sym],
                    "fee": round(fee, 2),
                    "cash": round(snap.cash, 2),
                    "equity": round(snap.equity, 2),
                    "simple_pct": None if sim is None else round(sim, 2),
                    "log_pct": None if log_ret is None else round(log_ret, 2),
                    "signal": snap.signals.get(primary_sym, "Hold / Flat"),
                }
            )

        return {
            "rule_mode": req.rule_mode,
            "engine": req.engine if can_run_cpp else "python",
            "parity_verified": parity_verified,
            "rows": rows,
            "lines": lines,
            "metrics": result.metrics,
            "formula_equity": formula_equity,
        }


@app.post("/api/analytics/run")
def run_analytics_experiment(req: AnalyticsRequest) -> dict[str, Any]:
    """Run a strategy on a cataloged Parquet dataset, compute Sharpe CI, plot, and log."""
    catalog = _ensure_catalog()
    try:
        ds = catalog.get_dataset(req.dataset_id)
        bars_by_sym = load_parquet_bars(REPO_ROOT / ds.parquet_path)
    except (KeyError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    symbols = sorted(bars_by_sym.keys())
    try:
        if req.strategy == "fixed_day":
            strategy = FixedDayStrategy(
                symbol=symbols[0],
                buy_day=req.buy_day,
                sell_day=req.sell_day,
                shares=req.target_shares,
            )
        elif req.strategy == "sma":
            strategy = SmaThresholdStrategy(
                symbols=symbols,
                window=req.window,
                target_shares=req.target_shares,
            )
        else:
            strategy = MomentumStrategy(
                symbols=symbols,
                lookback=req.window,
                threshold_pct=req.threshold_pct,
                target_shares=req.target_shares,
            )

        exec_cfg = ExecutionConfig(
            fee_rate=req.fee_rate,
            slippage_bps=req.slippage_bps,
        )
        result = BacktestEngine(exec_cfg).run(bars_by_sym, strategy, initial_cash=req.starting_cash)
        rets = daily_returns_from_result(result)
        ci, samples = circular_block_bootstrap_sharpe(
            rets,
            n_bootstrap=req.n_bootstrap,
            block_size=req.block_size,
            confidence_level=0.95,
            seed=req.seed,
            return_samples=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    prefix = f"{ds.dataset_id}_v{ds.version}_{strategy.name}_s{req.seed}"
    figs = save_backtest_charts(result, FIGURES_DIR, prefix=prefix, sharpe_samples=samples, sharpe_ci=ci)
    figure_url = f"/api/figures/{figs[0].name}"

    experiment_id = None
    if req.log_experiment:
        tracker = ExperimentTracker(REPO_ROOT)
        exp = tracker.log_experiment(
            dataset_id=ds.dataset_id,
            dataset_version=ds.version,
            result=result,
            sharpe_ci=ci,
            figure_paths=figs,
            notes="Logged via Singularity Analytics UI",
        )
        experiment_id = exp.experiment_id

    return {
        "experiment_id": experiment_id,
        "dataset_id": ds.dataset_id,
        "dataset_version": ds.version,
        "symbols": symbols,
        "date_range": f"{result.dates[0]}..{result.dates[-1]}",
        "strategy": strategy.name,
        "metrics": result.metrics,
        "sharpe_ci": ci.to_dict(),
        "figure_url": figure_url,
    }


@app.get("/api/experiments")
def list_experiments() -> dict[str, Any]:
    """Return logged reproducible experiments from SQLite."""
    tracker = ExperimentTracker(REPO_ROOT)
    items = tracker.list_experiments(limit=30)
    return {
        "experiments": [
            {
                "experiment_id": e.experiment_id,
                "created_at_utc": e.created_at_utc,
                "dataset_id": e.dataset_id,
                "dataset_version": e.dataset_version,
                "symbols": e.symbols,
                "date_range": e.date_range,
                "strategy_name": e.strategy_name,
                "strategy_config": e.strategy_config,
                "execution_config": e.execution_config,
                "metrics": e.metrics,
                "sharpe_ci": e.sharpe_ci,
                "figure_paths": e.figure_paths,
            }
            for e in items
        ]
    }


@app.post("/api/validate")
def run_validation_endpoint() -> dict[str, Any]:
    """Execute the reusable Week 1 Python + C++ validation suite."""
    return run_week1_validation_suite()


@app.post("/api/universe/sample")
def run_universe_sample(req: SampleRequest) -> dict[str, Any]:
    """Run NIFTY 500 Stratified Random Sampling."""
    csv_path = DATA_DIR / "raw" / "ind_nifty500list.csv"
    try:
        constituents = load_constituents(csv_path)
        allocations, selected = stratified_sample(constituents, req.sample_size, req.seed)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "seed": req.seed,
        "sample_size": req.sample_size,
        "total_constituents": len(constituents),
        "sector_count": len(allocations),
        "allocations": [
            {
                "industry": a.industry,
                "total_count": a.total_count,
                "total_pct": round(a.total_pct, 2),
                "exact_quota": round(a.exact_quota, 2),
                "selected_count": a.selected_count,
                "selected_pct": round(a.selected_pct, 2),
            }
            for a in allocations
        ],
        "selected": [
            {
                "industry": s.industry,
                "symbol": s.symbol,
                "company_name": s.company_name,
                "series": s.series,
                "isin_code": s.isin_code,
            }
            for s in selected
        ],
    }


@app.get("/api/universe/sunpharma-raw")
def get_sunpharma_raw() -> dict[str, Any]:
    """Return raw December 2026 OHLCV rows for SUNPHARMA."""
    raw_path = DATA_DIR / "raw" / "SUNPHARMA_raw.csv"
    if not raw_path.is_file():
        raise HTTPException(status_code=404, detail="Missing SUNPHARMA_raw.csv")
    with raw_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {"ticker": "SUNPHARMA", "rows": rows}


@app.get("/api/orderbook/presets")
def list_orderbook_presets() -> dict[str, Any]:
    """Return Guide 02 main and test-folder scenarios."""
    g2_dir = FIXTURES_DIR / "guide02"
    presets: dict[str, dict[str, str]] = {
        "main": {
            "label": "Main 10 Events (Guide 02)",
            "orders": _read_text(g2_dir / "orders.txt"),
            "expected": _read_text(g2_dir / "expected.txt"),
        }
    }
    for sub in ("fifo", "levels", "sweep", "cancel", "empty", "no_cross", "my_test"):
        sub_dir = g2_dir / "tests" / sub
        if (sub_dir / "orders.txt").is_file() and (sub_dir / "expected.txt").is_file():
            presets[sub] = {
                "label": f"tests/{sub}",
                "orders": _read_text(sub_dir / "orders.txt"),
                "expected": _read_text(sub_dir / "expected.txt"),
            }
    return {"presets": presets}


@app.post("/api/orderbook/run")
def execute_orderbook(req: OrderBookRequest) -> dict[str, Any]:
    """Run Guide 02 order events across both Python and C++17 Limit Order Books."""
    if not req.orders_text.strip():
        raise HTTPException(status_code=400, detail="Order input cannot be empty")

    raw_lines = req.orders_text.splitlines()
    try:
        py_lines, snapshot = run_guide02_lines(raw_lines)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    with tempfile.TemporaryDirectory() as tmpdir:
        orders_path = Path(tmpdir) / "orders.txt"
        orders_path.write_text(req.orders_text, encoding="utf-8")
        cpp_rc, cpp_lines, cpp_err = run_cpp_guide02(orders_path)

    if cpp_rc != 0:
        raise HTTPException(status_code=400, detail=cpp_err or "C++ OrderBook failed")

    fill_count = 0
    shares_traded = 0
    money_traded = 0
    for line in py_lines:
        parts = line.split()
        if parts[0] == "FILL":
            fill_count += 1
            price = int(parts[3])
            qty = int(parts[4])
            shares_traded += qty
            money_traded += price * qty

    matches_expected: bool | None = None
    if req.preset_id:
        presets = list_orderbook_presets()["presets"]
        if req.preset_id in presets:
            exp_lines = [l.strip() for l in presets[req.preset_id]["expected"].splitlines() if l.strip()]
            matches_expected = py_lines == exp_lines and cpp_lines == exp_lines

    return {
        "parity_verified": py_lines == cpp_lines,
        "matches_expected": matches_expected,
        "lines": py_lines,
        "snapshot": snapshot,
        "totals": {
            "fill_count": fill_count,
            "shares_traded": shares_traded,
            "money_traded": money_traded,
            "avg_price": round(money_traded / shares_traded, 2) if shares_traded > 0 else None,
        },
    }


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")

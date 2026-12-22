"""Reproducible experiment logging backed by SQLite and JSON metrics exports."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from research.backtester.models import BacktestResult
from research.statistics.bootstrap import SharpeConfidenceInterval


@dataclass(frozen=True)
class ExperimentRecord:
    """Immutable metadata and results record for one backtest experiment."""

    experiment_id: str
    created_at_utc: str
    dataset_id: str
    dataset_version: int
    symbols: list[str]
    date_range: str
    strategy_name: str
    strategy_config: dict[str, Any]
    execution_config: dict[str, Any]
    initial_cash: float
    metrics: dict[str, Any]
    sharpe_ci: dict[str, Any] | None
    figure_paths: list[str]
    notes: str = ""


class ExperimentTracker:
    """Persists every backtest run with exact dataset version, config, and metrics."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self.db_path = repo_root / "data" / "metadata" / "experiments.db"
        self.metrics_dir = repo_root / "reports" / "metrics"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.metrics_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    experiment_id TEXT PRIMARY KEY,
                    created_at_utc TEXT NOT NULL,
                    dataset_id TEXT NOT NULL,
                    dataset_version INTEGER NOT NULL,
                    symbols_json TEXT NOT NULL,
                    date_range TEXT NOT NULL,
                    strategy_name TEXT NOT NULL,
                    strategy_config_json TEXT NOT NULL,
                    execution_config_json TEXT NOT NULL,
                    initial_cash REAL NOT NULL,
                    metrics_json TEXT NOT NULL,
                    sharpe_ci_json TEXT,
                    figure_paths_json TEXT NOT NULL,
                    notes TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def log_experiment(
        self,
        dataset_id: str,
        dataset_version: int,
        result: BacktestResult,
        sharpe_ci: SharpeConfidenceInterval | None = None,
        figure_paths: list[Path] | None = None,
        notes: str = "",
    ) -> ExperimentRecord:
        """Record an experiment run into SQLite and export a JSON report."""
        if not dataset_id.strip():
            raise ValueError("dataset_id is required when logging an experiment")

        exp_id = f"exp_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        date_range = f"{result.dates[0]}..{result.dates[-1]}"

        rel_figs: list[str] = []
        for p in figure_paths or []:
            try:
                rel_figs.append(str(p.relative_to(self.repo_root)).replace("\\", "/"))
            except ValueError:
                rel_figs.append(str(p).replace("\\", "/"))

        ci_dict = sharpe_ci.to_dict() if sharpe_ci is not None else None

        record = ExperimentRecord(
            experiment_id=exp_id,
            created_at_utc=created_at,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            symbols=list(result.symbols),
            date_range=date_range,
            strategy_name=result.strategy_name,
            strategy_config=dict(result.strategy_config),
            execution_config=dict(result.execution_config),
            initial_cash=result.initial_cash,
            metrics=dict(result.metrics),
            sharpe_ci=ci_dict,
            figure_paths=rel_figs,
            notes=notes,
        )

        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO experiments (
                    experiment_id, created_at_utc, dataset_id, dataset_version,
                    symbols_json, date_range, strategy_name, strategy_config_json,
                    execution_config_json, initial_cash, metrics_json,
                    sharpe_ci_json, figure_paths_json, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.experiment_id,
                    record.created_at_utc,
                    record.dataset_id,
                    record.dataset_version,
                    json.dumps(record.symbols),
                    record.date_range,
                    record.strategy_name,
                    json.dumps(record.strategy_config),
                    json.dumps(record.execution_config),
                    record.initial_cash,
                    json.dumps(record.metrics),
                    json.dumps(record.sharpe_ci) if record.sharpe_ci is not None else None,
                    json.dumps(record.figure_paths),
                    record.notes,
                ),
            )
            conn.commit()

        json_path = self.metrics_dir / f"{exp_id}.json"
        json_path.write_text(
            json.dumps(
                {
                    "experiment_id": record.experiment_id,
                    "created_at_utc": record.created_at_utc,
                    "dataset_id": record.dataset_id,
                    "dataset_version": record.dataset_version,
                    "symbols": record.symbols,
                    "date_range": record.date_range,
                    "strategy_name": record.strategy_name,
                    "strategy_config": record.strategy_config,
                    "execution_config": record.execution_config,
                    "initial_cash": record.initial_cash,
                    "metrics": record.metrics,
                    "sharpe_ci": record.sharpe_ci,
                    "figure_paths": record.figure_paths,
                    "notes": record.notes,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return record

    def list_experiments(self, limit: int = 50) -> list[ExperimentRecord]:
        """List recent logged experiments newest-first."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM experiments ORDER BY created_at_utc DESC LIMIT ?",
                (limit,),
            ).fetchall()

        records: list[ExperimentRecord] = []
        for row in rows:
            records.append(
                ExperimentRecord(
                    experiment_id=row[0],
                    created_at_utc=row[1],
                    dataset_id=row[2],
                    dataset_version=int(row[3]),
                    symbols=json.loads(row[4]),
                    date_range=row[5],
                    strategy_name=row[6],
                    strategy_config=json.loads(row[7]),
                    execution_config=json.loads(row[8]),
                    initial_cash=float(row[9]),
                    metrics=json.loads(row[10]),
                    sharpe_ci=json.loads(row[11]) if row[11] else None,
                    figure_paths=json.loads(row[12]),
                    notes=row[13],
                )
            )
        return records

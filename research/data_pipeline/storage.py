"""Reproducible Parquet/CSV storage and SQLite dataset metadata catalog."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from research.data_pipeline.validator import DataQualityReport


@dataclass(frozen=True)
class DatasetRecord:
    """Versioned dataset metadata stored in SQLite and JSON."""

    dataset_id: str
    version: int
    symbols: list[str]
    source: str
    retrieved_at_utc: str
    start_date: str
    end_date: str
    row_count: int
    raw_path: str
    parquet_path: str
    csv_path: str
    sha256: str
    quality_report: dict[str, Any]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class DatasetCatalog:
    """Manages versioned cleaned Parquet/CSV datasets and SQLite metadata records."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root
        self.processed_dir = repo_root / "data" / "processed"
        self.metadata_dir = repo_root / "data" / "metadata"
        self.db_path = self.metadata_dir / "catalog.db"
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS datasets (
                    dataset_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    symbols_json TEXT NOT NULL,
                    source TEXT NOT NULL,
                    retrieved_at_utc TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    row_count INTEGER NOT NULL,
                    raw_path TEXT NOT NULL,
                    parquet_path TEXT NOT NULL,
                    csv_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    quality_report_json TEXT NOT NULL,
                    PRIMARY KEY (dataset_id, version)
                )
                """
            )
            conn.commit()

    def register_dataset(
        self,
        dataset_id: str,
        cleaned_df: pd.DataFrame,
        quality_report: DataQualityReport,
        source: str,
        raw_path: Path,
        retrieved_at_utc: str | None = None,
    ) -> DatasetRecord:
        """Persist cleaned dataset to Parquet and CSV and record an immutable version."""
        timestamp = retrieved_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        csv_bytes = cleaned_df.to_csv(index=False).encode("utf-8")
        digest = _sha256_bytes(csv_bytes)

        with sqlite3.connect(self.db_path) as conn:
            existing = conn.execute(
                "SELECT version, sha256, retrieved_at_utc, parquet_path, csv_path FROM datasets "
                "WHERE dataset_id = ? ORDER BY version DESC LIMIT 1",
                (dataset_id,),
            ).fetchone()

            if existing and existing[1] == digest:
                # Re-running on identical cleaned content returns the existing immutable version.
                return self.get_dataset(dataset_id, version=int(existing[0]))

            next_version = (int(existing[0]) + 1) if existing else 1
            stem = f"{dataset_id}_v{next_version}"
            parquet_path = self.processed_dir / f"{stem}.parquet"
            csv_path = self.processed_dir / f"{stem}.csv"

            cleaned_df.to_parquet(parquet_path, index=False, engine="pyarrow")
            csv_path.write_bytes(csv_bytes)

            try:
                raw_rel = str(raw_path.relative_to(self.repo_root)).replace("\\", "/")
            except ValueError:
                raw_rel = str(raw_path).replace("\\", "/")
            pq_rel = str(parquet_path.relative_to(self.repo_root)).replace("\\", "/")
            csv_rel = str(csv_path.relative_to(self.repo_root)).replace("\\", "/")

            record = DatasetRecord(
                dataset_id=dataset_id,
                version=next_version,
                symbols=quality_report.symbols,
                source=source,
                retrieved_at_utc=timestamp,
                start_date=quality_report.start_date,
                end_date=quality_report.end_date,
                row_count=quality_report.row_count,
                raw_path=raw_rel,
                parquet_path=pq_rel,
                csv_path=csv_rel,
                sha256=digest,
                quality_report=quality_report.to_dict(),
            )

            conn.execute(
                """
                INSERT INTO datasets (
                    dataset_id, version, symbols_json, source, retrieved_at_utc,
                    start_date, end_date, row_count, raw_path, parquet_path,
                    csv_path, sha256, quality_report_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.dataset_id,
                    record.version,
                    json.dumps(record.symbols),
                    record.source,
                    record.retrieved_at_utc,
                    record.start_date,
                    record.end_date,
                    record.row_count,
                    record.raw_path,
                    record.parquet_path,
                    record.csv_path,
                    record.sha256,
                    json.dumps(record.quality_report),
                ),
            )
            conn.commit()

        manifest_path = self.metadata_dir / f"{stem}_meta.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "dataset_id": record.dataset_id,
                    "version": record.version,
                    "symbols": record.symbols,
                    "source": record.source,
                    "retrieved_at_utc": record.retrieved_at_utc,
                    "start_date": record.start_date,
                    "end_date": record.end_date,
                    "row_count": record.row_count,
                    "raw_path": record.raw_path,
                    "parquet_path": record.parquet_path,
                    "csv_path": record.csv_path,
                    "sha256": record.sha256,
                    "quality_report": record.quality_report,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return record

    def get_dataset(self, dataset_id: str, version: int | None = None) -> DatasetRecord:
        """Retrieve a dataset record by ID and optional version (defaults to latest)."""
        with sqlite3.connect(self.db_path) as conn:
            if version is None:
                row = conn.execute(
                    "SELECT * FROM datasets WHERE dataset_id = ? ORDER BY version DESC LIMIT 1",
                    (dataset_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM datasets WHERE dataset_id = ? AND version = ?",
                    (dataset_id, version),
                ).fetchone()
        if not row:
            raise KeyError(f"Dataset '{dataset_id}' (version={version}) not found in catalog")
        return self._row_to_record(row)

    def list_datasets(self) -> list[DatasetRecord]:
        """List all registered dataset versions ordered by ID and version descending."""
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM datasets ORDER BY dataset_id ASC, version DESC"
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    @staticmethod
    def _row_to_record(row: tuple[Any, ...]) -> DatasetRecord:
        return DatasetRecord(
            dataset_id=row[0],
            version=int(row[1]),
            symbols=json.loads(row[2]),
            source=row[3],
            retrieved_at_utc=row[4],
            start_date=row[5],
            end_date=row[6],
            row_count=int(row[7]),
            raw_path=row[8],
            parquet_path=row[9],
            csv_path=row[10],
            sha256=row[11],
            quality_report=json.loads(row[12]),
        )

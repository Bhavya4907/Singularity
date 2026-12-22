"""Statistical confidence intervals for strategy performance via circular block bootstrap."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Sequence

import numpy as np

from research.backtester.models import BacktestResult


TRADING_DAYS_PER_YEAR = 252.0


@dataclass(frozen=True)
class SharpeConfidenceInterval:
    """Reproducible block-bootstrap confidence interval for annualized Sharpe ratio."""

    point_estimate: float
    lower_bound: float
    upper_bound: float
    std_error: float
    confidence_level: float
    n_bootstrap: int
    block_size: int
    seed: int
    method: str
    n_observations: int
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def daily_returns_from_result(result: BacktestResult) -> np.ndarray:
    """Extract daily portfolio fractional returns [r_1, ..., r_T] from a BacktestResult."""
    equities = [result.initial_cash] + [snap.equity for snap in result.snapshots]
    returns = [
        (equities[i] / equities[i - 1] - 1.0)
        for i in range(1, len(equities))
        if equities[i - 1] > 0.0
    ]
    return np.asarray(returns, dtype=np.float64)


def compute_annualized_sharpe(
    daily_returns: np.ndarray,
    annualization: float = TRADING_DAYS_PER_YEAR,
    risk_free_daily: float = 0.0,
) -> float:
    """Compute sample annualized Sharpe ratio with Bessel correction (ddof=1)."""
    if daily_returns.size < 2:
        return 0.0
    excess = daily_returns - risk_free_daily
    std = float(np.std(excess, ddof=1))
    if not math.isfinite(std) or std <= 1e-12:
        return 0.0
    mean = float(np.mean(excess))
    return float((mean / std) * math.sqrt(annualization))


def circular_block_bootstrap_sharpe(
    daily_returns: Sequence[float] | np.ndarray,
    n_bootstrap: int = 2000,
    block_size: int | None = None,
    confidence_level: float = 0.95,
    seed: int = 42,
    annualization: float = TRADING_DAYS_PER_YEAR,
    risk_free_daily: float = 0.0,
    return_samples: bool = False,
) -> tuple[SharpeConfidenceInterval, np.ndarray | None]:
    """
    Estimate Sharpe ratio confidence intervals via Circular Block Bootstrap (Politis & Romano).

    Resamples contiguous blocks of length `block_size` with wrap-around indexing so
    short-horizon serial dependence in financial returns is preserved.
    """
    arr = np.asarray(daily_returns, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    n = int(arr.size)

    if n < 4:
        raise ValueError(f"Need at least 4 return observations for bootstrap CI, got {n}")
    if n_bootstrap < 100:
        raise ValueError("n_bootstrap must be >= 100")
    if not (0.5 < confidence_level < 1.0):
        raise ValueError("confidence_level must lie strictly between 0.5 and 1.0")

    chosen_block = max(2, int(round(n ** (1.0 / 3.0)))) if block_size is None else int(block_size)
    chosen_block = max(1, min(chosen_block, n))

    point = compute_annualized_sharpe(arr, annualization=annualization, risk_free_daily=risk_free_daily)
    rng = np.random.default_rng(seed)

    n_blocks = math.ceil(n / chosen_block)
    offsets = np.arange(chosen_block, dtype=np.int64)
    boot_sharpes = np.empty(n_bootstrap, dtype=np.float64)

    for b_idx in range(n_bootstrap):
        starts = rng.integers(0, n, size=n_blocks)
        idx_matrix = (starts[:, None] + offsets[None, :]) % n
        sample = arr[idx_matrix.ravel()[:n]]
        boot_sharpes[b_idx] = compute_annualized_sharpe(
            sample, annualization=annualization, risk_free_daily=risk_free_daily
        )

    alpha = 1.0 - confidence_level
    lower = float(np.quantile(boot_sharpes, alpha / 2.0))
    upper = float(np.quantile(boot_sharpes, 1.0 - alpha / 2.0))
    se = float(np.std(boot_sharpes, ddof=1))

    note = (
        f"Small sample warning: n={n} observations (< 30) yields wide intervals."
        if n < 30
        else ""
    )

    ci = SharpeConfidenceInterval(
        point_estimate=round(point, 4),
        lower_bound=round(lower, 4),
        upper_bound=round(upper, 4),
        std_error=round(se, 4),
        confidence_level=confidence_level,
        n_bootstrap=n_bootstrap,
        block_size=chosen_block,
        seed=seed,
        method="circular_block_bootstrap",
        n_observations=n,
        note=note,
    )
    return ci, (boot_sharpes if return_samples else None)

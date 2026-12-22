"""Headless Matplotlib visualization generator for equity, drawdown, and bootstrap Sharpe."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from research.backtester.models import BacktestResult  # noqa: E402
from research.statistics.bootstrap import SharpeConfidenceInterval  # noqa: E402


def save_backtest_charts(
    result: BacktestResult,
    out_dir: Path,
    prefix: str,
    sharpe_samples: np.ndarray | None = None,
    sharpe_ci: SharpeConfidenceInterval | None = None,
) -> list[Path]:
    """Render an equity + drawdown (+ optional bootstrap Sharpe) PNG tear-sheet."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dates = ["Start"] + list(result.dates)
    equities = np.asarray([result.initial_cash] + [s.equity for s in result.snapshots], dtype=float)
    peaks = np.maximum.accumulate(equities)
    drawdowns = np.where(peaks > 0.0, 100.0 * (equities / peaks - 1.0), 0.0)

    has_hist = sharpe_samples is not None and sharpe_ci is not None
    n_panels = 3 if has_hist else 2
    fig, axes = plt.subplots(n_panels, 1, figsize=(10, 3.6 * n_panels), dpi=130)
    fig.patch.set_facecolor("#0b0d12")

    for ax in axes:
        ax.set_facecolor("#11151f")
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        for spine in ax.spines.values():
            spine.set_color("#232a3b")
        ax.grid(color="#1f2937", linestyle="--", linewidth=0.6, alpha=0.6)

    x_idx = np.arange(len(dates))
    axes[0].plot(x_idx, equities, color="#f97316", linewidth=2.2, marker="o", markersize=4, label="Portfolio Equity")
    axes[0].axhline(result.initial_cash, color="#64748b", linestyle="--", linewidth=1.1, label="Starting Cash")
    axes[0].set_title(
        f"{result.strategy_name} — Equity Curve ({', '.join(result.symbols)})",
        color="#f3f4f6",
        fontsize=11,
        fontweight="bold",
    )
    axes[0].set_ylabel("Equity (INR)", color="#cbd5e1", fontsize=9)
    axes[0].set_xticks(x_idx)
    axes[0].set_xticklabels(dates, rotation=25, ha="right")
    axes[0].legend(facecolor="#171c29", edgecolor="#232a3b", labelcolor="#f3f4f6", fontsize=8)

    axes[1].fill_between(x_idx, drawdowns, 0.0, color="#f43f5e", alpha=0.28)
    axes[1].plot(x_idx, drawdowns, color="#f43f5e", linewidth=1.6)
    axes[1].set_title("Underwater Drawdown (%)", color="#f3f4f6", fontsize=10, fontweight="bold")
    axes[1].set_ylabel("Drawdown (%)", color="#cbd5e1", fontsize=9)
    axes[1].set_xticks(x_idx)
    axes[1].set_xticklabels(dates, rotation=25, ha="right")

    if has_hist and sharpe_samples is not None and sharpe_ci is not None:
        axes[2].hist(sharpe_samples, bins=35, color="#38bdf8", alpha=0.65, edgecolor="#0b0d12")
        axes[2].axvline(sharpe_ci.point_estimate, color="#f97316", linewidth=2.0, label=f"Point: {sharpe_ci.point_estimate:.2f}")
        axes[2].axvline(sharpe_ci.lower_bound, color="#10b981", linestyle="--", linewidth=1.5, label=f"Lower CI: {sharpe_ci.lower_bound:.2f}")
        axes[2].axvline(sharpe_ci.upper_bound, color="#10b981", linestyle="--", linewidth=1.5, label=f"Upper CI: {sharpe_ci.upper_bound:.2f}")
        axes[2].set_title(
            f"Circular Block Bootstrap Sharpe ({int(sharpe_ci.confidence_level*100)}% CI, block={sharpe_ci.block_size}, seed={sharpe_ci.seed})",
            color="#f3f4f6",
            fontsize=10,
            fontweight="bold",
        )
        axes[2].set_xlabel("Annualized Sharpe Ratio", color="#cbd5e1", fontsize=9)
        axes[2].set_ylabel("Frequency", color="#cbd5e1", fontsize=9)
        axes[2].legend(facecolor="#171c29", edgecolor="#232a3b", labelcolor="#f3f4f6", fontsize=8)

    fig.tight_layout(pad=1.8)
    out_file = out_dir / f"{prefix}_tear_sheet.png"
    fig.savefig(out_file, facecolor=fig.get_facecolor())
    plt.close(fig)
    return [out_file]

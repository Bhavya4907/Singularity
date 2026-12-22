"""Cross-platform resolver and subprocess runner for the C++17 Week 1 reference engine."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
CPP_SOURCE = REPO_ROOT / "research" / "backtester" / "cpp" / "backtest.cpp"


def _binary_name() -> str:
    return "week1_backtest_cpp.exe" if sys.platform.startswith("win") else "week1_backtest_cpp"


def resolve_or_build_cpp_binary() -> Path:
    """
    Locate a pre-built C++ Week 1 binary across OSes, or compile from source on demand.

    Avoids Windows-specific .exe assumptions when running on Linux/macOS/CI.
    """
    env_bin = os.environ.get("SINGULARITY_CPP_BIN")
    if env_bin:
        candidate = Path(env_bin)
        if candidate.is_file():
            return candidate

    exe_name = _binary_name()
    candidates = [
        REPO_ROOT / "build" / exe_name,
        REPO_ROOT / "build" / "Release" / exe_name,
        REPO_ROOT / "research" / "backtester" / "cpp" / exe_name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    compiler = shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")
    if not compiler:
        raise FileNotFoundError(
            "No C++17 compiler or prebuilt Week 1 binary found (set SINGULARITY_CPP_BIN or build with CMake)."
        )
    if not CPP_SOURCE.is_file():
        raise FileNotFoundError(f"Missing C++ source file: {CPP_SOURCE}")

    target_bin = REPO_ROOT / "build" / exe_name
    target_bin.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(CPP_SOURCE),
            "-o",
            str(target_bin),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to compile C++ reference binary:\n{proc.stderr}")
    return target_bin


def run_cpp_week1(
    csv_path: Path,
    cash: float = 1000.0,
    buy_day: int = 2,
    sell_day: int = 5,
    shares: int = 5,
    fee_rate: float = 0.001,
) -> tuple[int, list[str], str]:
    """Execute the cross-platform C++17 Week 1 binary and return (returncode, stdout_lines, stderr)."""
    bin_path = resolve_or_build_cpp_binary()
    proc = subprocess.run(
        [
            str(bin_path),
            "--csv",
            str(csv_path),
            "--cash",
            str(cash),
            "--buy-day",
            str(buy_day),
            "--sell-day",
            str(sell_day),
            "--shares",
            str(shares),
            "--fee-rate",
            str(fee_rate),
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return proc.returncode, lines, proc.stderr.strip()

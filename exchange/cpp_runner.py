"""Cross-platform resolver and subprocess runner for the C++17 Limit Order Book CLI."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
EXCHANGE_INC = REPO_ROOT / "exchange" / "include"
EXCHANGE_SRC = REPO_ROOT / "exchange" / "src" / "order_book.cpp"
CLI_SRC = REPO_ROOT / "exchange" / "src" / "guide02_cli.cpp"


def _binary_name() -> str:
    return "guide02_orderbook_cpp.exe" if sys.platform.startswith("win") else "guide02_orderbook_cpp"


def resolve_or_build_orderbook_binary() -> Path:
    """Locate prebuilt C++ OrderBook binary across OSes or compile on demand."""
    env_bin = os.environ.get("SINGULARITY_GUIDE02_CPP_BIN")
    if env_bin:
        cand = Path(env_bin)
        if cand.is_file():
            return cand

    exe_name = _binary_name()
    for cand in (
        REPO_ROOT / "build" / exe_name,
        REPO_ROOT / "build" / "Release" / exe_name,
    ):
        if cand.is_file():
            return cand

    compiler = shutil.which("g++") or shutil.which("c++") or shutil.which("clang++")
    if not compiler:
        raise FileNotFoundError("No C++17 compiler or prebuilt guide02_orderbook_cpp binary found.")

    target = REPO_ROOT / "build" / exe_name
    target.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Wpedantic",
            "-Werror",
            f"-I{EXCHANGE_INC}",
            str(EXCHANGE_SRC),
            str(CLI_SRC),
            "-o",
            str(target),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to compile C++ OrderBook CLI:\n{proc.stderr}")
    return target


def run_cpp_guide02(orders_path: Path) -> tuple[int, list[str], str]:
    """Execute the C++17 Guide 02 OrderBook CLI against an orders.txt path."""
    bin_path = resolve_or_build_orderbook_binary()
    proc = subprocess.run(
        [str(bin_path), "--orders", str(orders_path)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return proc.returncode, lines, proc.stderr.strip()

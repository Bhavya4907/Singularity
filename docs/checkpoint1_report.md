# Checkpoint 1 Report — Singularity (Genesis 2.0)

**Target Milestone:** Checkpoint 1 (December 25, 2026)  
**Track:** CEV × ACM SVNIT · Genesis 2.0 FinTech Track (*"Build the market. Then beat it."*)  
**Scope Completed:** Week 0 (Universe Selection), Week 1 Guide 01 (Verified Accounting Backtester & Validation), Week 1 Guide 02 (Limit Order Book & Matching Engine), Phase 1 (Modular Audit & Refactor), Phase 2 (Versioned Research Engine & Statistical Rigor), and Phase 3 Core Exchange Engine (`exchange/`).

---

## 1. Week 0 — Unbiased Universe Selection (`NIFTY 500` → 50 Stocks)

- **Source:** Official NSE Indices constituent CSV (`data/raw/ind_nifty500list.csv`, `500` companies across `20` industries, preserved untouched).
- **Method:** Stratified Random Sampling (`research/data_pipeline/universe.py`) grouping by `Industry`, sorting tickers alphabetically by `Symbol` inside each sector (ensuring row-order invariance), apportioning integer quotas via **Largest Remainder (Hamilton) integer arithmetic** (`(N_s * 50) // 500` + remainders), and sampling without replacement using fixed seed `42` (`random.Random(42).sample(...)`) with **zero manual substitutions**.
- **Verification:** Re-running with `--seed 42` or reversed CSV rows produces `0` diff lines against `data/processed/selected_50.csv` and `data/processed/sector_breakdown.csv` (verified in `tests/regression/test_week0_preservation.py`).
- **Known Limitation (Survivorship Bias):** Current NIFTY 500 membership excludes historical delistings/removals; multi-year historical simulations must treat returns as survivorship-biased until point-in-time historical constituent lists are added.

---

## 2. Week 1 — Verified Accounting Engine & Adversarial Validation

### Practice Lab (`tests/fixtures/week1_practice/`)
- **Rule A:** Starting cash `₹1,000.00`, buy `5` shares at Day 2 open (`₹102`), sell `5` at Day 5 open (`₹110`), fee `0.1%` per trade side.
- **Verified Output:** Final equity **`₹1,038.94`**, total fees **`₹1.06`** (`₹0.51 + ₹0.55`), `0` diff against `expected.txt` in both Python and C++17.
- **Practice Rule B (`Backtesting 101` Section 4):** 3-day close SMA threshold strategy matches hand calculation **`₹993.95`** (fees `₹0.55`).

### Own Week 0 Stock Submission (`SUNPHARMA`, `2026-12-07` to `2026-12-11`)
- **Stock Selection & Corporate Action Check:** `SUNPHARMA` (#37 in `selected_50.csv`), 5 consecutive trading days cross-verified on Equitypandit & StockAnalysis with **no stock split, bonus issue, or ex-dividend** in December 2026.
- **Rule:** Starting cash `₹10,000.00`, buy `4` shares on Day 1 open (`2026-12-07` at `₹1,885.70`), sell `4` shares on Day 4 open (`2026-12-10` at `₹1,927.40`), `0.1%` fee per side.
- **Formula Check:**
  $$\text{Final Equity} = 10000 + 4(1927.40 - 1885.70) - 0.001 \times 4(1885.70 + 1927.40) = 10151.5476 \to \mathbf{₹10,151.55}$$
  Matches both Python and C++17 outputs (`actual.txt`) to the paisa.
- **Three-Line Summary:**
  1. *Stock's biggest daily move:* `2026-12-10` (`-0.99%`, close fell from `₹1,937.10` to `₹1,918.00`).
  2. *Account's biggest daily change:* `2026-12-07` (`+₹109.66`, `+1.10%`), from buying 4 shares at `₹1,885.70` and closing at `₹1,915.00` (net of `₹7.54` buy fee).
  3. *Total fees paid:* `₹15.25` (`₹7.54` buy + `₹7.71` sell).

### Adversarial Validation Suite (`Tests 0, A–E, Bug E Fix, Negative Cash`)
| Test | Scenario | Expected | Python & C++ Result |
|---|---|---|---|
| `0` | Baseline practice | Matches `expected.txt` (`1038.94`) | Pass (`0` diff lines) |
| `A` | Fee rate `0` | Final equity `1040.00` | Pass (`1040.00`) |
| `B` | All prices `100` | Final equity `999.00` (`0.50` fee x2) | Pass (`999.00`) |
| `C` | Last open `110 → 90` | Days 1–4 unchanged; Day 5 `939.04` | Pass (`Days 1-4 identical; 939.04`) |
| `D` | Day 3 close `0` | Stop with `Bad price on 2026-01-07` | Pass (exit `1`) |
| `E` | Duplicate Day 2 row | Reject duplicate date (fixes starter row-count bug) | Pass (`Duplicate date detected: 2026-01-06`) |
| `E2` | Out-of-order dates | Reject non-monotonic dates | Pass (`Dates must be strictly oldest-first`) |
| `NEG` | `SUNPHARMA` with `₹5,000` | Reject negative cash buy | Pass (`Insufficient cash on 2026-12-07`) |

---

## 3. Phase 1 & Phase 2 Architecture — Research Engine

1. **Versioned Data Pipeline (`research/data_pipeline/`):**
   - Preserves raw CSVs untouched (`data/raw/`), validates OHLCV bounds, duplicates, and missing weekdays (`validator.py`), writes cleaned **Parquet + CSV** files (`data/processed/`), and logs SHA-256 checksums + UTC timestamps in SQLite (`data/metadata/catalog.db`).
2. **Modular General-Purpose Backtester (`research/backtester/`, `research/portfolio/`):**
   - Removes the 5-day restriction; supports arbitrary date ranges, multiple symbols, configurable slippage (`bps`), commission rates, sells-before-buys deterministic ordering, and Parquet or CSV ingestion.
3. **Reusable Strategy Contract (`research/strategies/`):**
   - `Strategy` abstract interface (`base.py`) separating pre-scheduled open rules (`FixedDayStrategy`) from causal close-triggered signals (`SmaThresholdStrategy`, `MomentumStrategy`).
4. **Look-Ahead-Bias Defence (`tests/anti_bias/test_lookahead_defence.py`):**
   - Engine slices `tuple(bars[:t+1])` strictly up to day `t` before invoking `on_close()`, queuing targets for `t+1` open.
   - Adversarial future-mutation tests (`*10`, `*0.05`, truncation after cutoff `T`) confirm bit-for-bit identical prefix signals, fills, cash, and equity.
5. **Statistical Rigor & Experiment Tracking (`research/statistics/`, `research/experiments/`):**
   - Implements **Circular Block Bootstrap** (`circular_block_bootstrap_sharpe`, fixed seed `42`, `n_bootstrap=2000`, `block_size=3`) to quantify Sharpe ratio uncertainty.
   - On short 12-day windows (`SUNPHARMA`, `SUNPHARMA + TECHM`), 95% confidence intervals span zero (`[-4.58, 12.05]`, `[-4.38, 12.78]`, `[-0.73, 17.97]`), demonstrating statistically why short-window backtests cannot prove alpha.
   - All experiments, configs, metrics, Sharpe CIs, and Matplotlib tear sheets are recorded reproducibly in SQLite (`experiments.db`) and JSON (`reports/metrics/`).
6. **UI Integration & Cross-Platform CI:**
   - FastAPI backend (`ui/backend/app.py`) delegates completely to `research.*` and resolves C++ binaries cross-platform via `cpp_runner.py`.
   - Frontend (`ui/frontend/`) offers 5 live sections: *Strategy Lab & Backtester*, *Analytics & Experiments*, *Data Management*, *Validation · A–E*, and *Week 0 · NIFTY 500*.

---

## 4. Week 1 Guide 02 & Phase 3 Exchange Engine (`exchange/`)

- **Guide 02 Deliverables (`Y:\Singularity_Week1_Guide02\`):**
  - `worksheet.csv`: All 10 orders worked by hand (`17` shares traded, final resting bid `G:1 @ ₹99`).
  - `DESIGN.md`: Documents book representation, price-time priority, $O(1)$ middle-of-queue cancellation via doubly-linked lists + ID locator map, invalid/reused ID rejection, and Week 2 Contract 2 JSON/tick roadmap.
  - `tests/my_test/`: Custom adversarial test (sell limit waiting + empty bid + market sell expiring without self-trading sellers).
  - Both `orderbook.py` and `orderbook.cpp` match `expected.txt` across **all 8 cases** (`main`, `empty`, `no_cross`, `fifo`, `levels`, `cancel`, `sweep`, `my_test`) with `0` diff lines.
- **Modular C++17 & Python Exchange Library (`singularity/exchange/`):**
  - Integer `int64_t` ticks/quantities (`order_book.hpp` / `order_book.cpp`) with `std::map` price levels + `std::list` FIFO queues + `std::unordered_map` $O(1)$ cancel + runtime invariant checker (`verify_invariants()`).
  - CMake targets (`singularity_exchange`, `guide02_orderbook_cpp`, `test_order_book_cpp`, and optional GoogleTest `exchange_gtest` enabled in CI).
  - Integrated into UI Tab 2 (**Order Book · Guide 02**) showing live Python + C++17 parity, depth book, spread/mid, and trade totals (`17` shares, `₹1,707`, `₹100.41` avg).

---

## 5. Verification & Checkpoint 1 Readiness Checklist

- [x] `pytest -v` passes across regression (Week 0, Week 1 Guide 01, Week 1 Guide 02), unit, integration, statistical, data-pipeline, and anti-look-ahead suites.
- [x] Standalone C++17 `test_order_book_cpp` compiles (`-Wall -Wextra -Wpedantic -Werror`) and passes.
- [x] `CMakeLists.txt` and `.github/workflows/ci.yml` configured for CMake + CTest + GoogleTest + pytest CI.
- [x] Week 0, Week 1 Guide 01, and Week 1 Guide 02 submission folders preserved and validated.
- [ ] Manual teammate sign-off: fill `[Your Name]`, `[Different Teammate Name]`, and Git commit ID in `Y:\Singularity_Week1_Submission\README.md` / `VALIDATION.md` and `Y:\Singularity_Week1_Guide02\README.md` / `VALIDATION.md` / `DESIGN.md`, then push `Y:\singularity\` to GitHub.

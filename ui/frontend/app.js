const state = {
  datasets: {},
  lastLines: [],
  selectedCompanies: [],
  validationLoaded: false,
  universeLoaded: false,
  catalogLoaded: false,
  analyticsLoaded: false,
  orderbookLoaded: false,
  obPresets: {},
};

const els = {
  tabButtons: document.querySelectorAll(".tab-btn"),
  tabPanels: document.querySelectorAll(".tab-panel"),
  datasetSelect: document.getElementById("dataset-select"),
  csvInput: document.getElementById("csv-input"),
  engineSelect: document.getElementById("engine-select"),
  ruleMode: document.getElementById("rule-mode"),
  ruleAControls: document.getElementById("rule-a-controls"),
  ruleBControls: document.getElementById("rule-b-controls"),
  startingCash: document.getElementById("starting-cash"),
  sharesInput: document.getElementById("shares-input"),
  buyDay: document.getElementById("buy-day"),
  sellDay: document.getElementById("sell-day"),
  bStartingCash: document.getElementById("b-starting-cash"),
  bTargetShares: document.getElementById("b-target-shares"),
  bWindow: document.getElementById("b-window"),
  bThreshold: document.getElementById("b-threshold"),
  feeRate: document.getElementById("fee-rate"),
  slippageBps: document.getElementById("slippage-bps"),
  runBacktestBtn: document.getElementById("run-backtest-btn"),
  downloadActualBtn: document.getElementById("download-actual-btn"),
  backtestAlert: document.getElementById("backtest-alert"),
  verificationBadges: document.getElementById("verification-badges"),
  kpiEquity: document.getElementById("kpi-equity"),
  kpiEquitySub: document.getElementById("kpi-equity-sub"),
  kpiReturn: document.getElementById("kpi-return"),
  kpiStockReturn: document.getElementById("kpi-stock-return"),
  kpiFees: document.getElementById("kpi-fees"),
  kpiDrawdown: document.getElementById("kpi-drawdown"),
  kpiDrawdownSub: document.getElementById("kpi-drawdown-sub"),
  chartContainer: document.getElementById("equity-chart-container"),
  ledgerBody: document.getElementById("ledger-body"),
  threeLineSummary: document.getElementById("three-line-summary"),
  rawOutputBox: document.getElementById("raw-output-box"),
  runValidationBtn: document.getElementById("run-validation-btn"),
  validationBadge: document.getElementById("validation-overall-badge"),
  validationBody: document.getElementById("validation-body"),
  universeSeed: document.getElementById("universe-seed"),
  universeSize: document.getElementById("universe-size"),
  runSampleBtn: document.getElementById("run-sample-btn"),
  sectorBody: document.getElementById("sector-body"),
  selectedBody: document.getElementById("selected-body"),
  universeFilter: document.getElementById("universe-filter"),
  universeMeta: document.getElementById("universe-meta"),
  anDataset: document.getElementById("an-dataset"),
  anStrategy: document.getElementById("an-strategy"),
  anCash: document.getElementById("an-cash"),
  anShares: document.getElementById("an-shares"),
  anWindow: document.getElementById("an-window"),
  anSlippage: document.getElementById("an-slippage"),
  anSeed: document.getElementById("an-seed"),
  anNboot: document.getElementById("an-nboot"),
  anBlock: document.getElementById("an-block"),
  runAnalyticsBtn: document.getElementById("run-analytics-btn"),
  anAlert: document.getElementById("an-alert"),
  anAnnRet: document.getElementById("an-ann-ret"),
  anTotRet: document.getElementById("an-tot-ret"),
  anSharpe: document.getElementById("an-sharpe"),
  anSharpeCi: document.getElementById("an-sharpe-ci"),
  anVol: document.getElementById("an-vol"),
  anTurnover: document.getElementById("an-turnover"),
  anWinrate: document.getElementById("an-winrate"),
  anCosts: document.getElementById("an-costs"),
  anExpBadge: document.getElementById("an-exp-badge"),
  anFigureBox: document.getElementById("an-figure-box"),
  anNote: document.getElementById("an-note"),
  experimentsBody: document.getElementById("experiments-body"),
  refreshCatalogBtn: document.getElementById("refresh-catalog-btn"),
  catalogBody: document.getElementById("catalog-body"),
  obPreset: document.getElementById("ob-preset"),
  obOrders: document.getElementById("ob-orders"),
  runObBtn: document.getElementById("run-ob-btn"),
  obAlert: document.getElementById("ob-alert"),
  obBadges: document.getElementById("ob-badges"),
  obTop: document.getElementById("ob-top"),
  obSpread: document.getElementById("ob-spread"),
  obShares: document.getElementById("ob-shares"),
  obFills: document.getElementById("ob-fills"),
  obMoney: document.getElementById("ob-money"),
  obAvg: document.getElementById("ob-avg"),
  obOpenCount: document.getElementById("ob-open-count"),
  obDepthBody: document.getElementById("ob-depth-body"),
  obOutputBox: document.getElementById("ob-output-box"),
};

function fmtCurrency(val) {
  return `₹${Number(val).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtSigned(val, suffix = "") {
  const num = Number(val);
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(2)}${suffix}`;
}

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function switchTab(tabName) {
  els.tabButtons.forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  els.tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });

  if (tabName === "validation" && !state.validationLoaded) {
    runValidation();
  }
  if (tabName === "universe" && !state.universeLoaded) {
    runUniverseSample();
  }
  if (tabName === "data" && !state.catalogLoaded) {
    loadCatalog();
  }
  if (tabName === "analytics" && !state.analyticsLoaded) {
    initAnalyticsTab();
  }
  if (tabName === "orderbook" && !state.orderbookLoaded) {
    initOrderBookTab();
  }
}

function renderEquityChart(startingCash, rows) {
  const points = [{ label: "Start", equity: startingCash }].concat(
    rows.map((r) => ({ label: r.date.slice(5), equity: r.equity }))
  );

  const width = 760;
  const height = 220;
  const padL = 72;
  const padR = 24;
  const padT = 20;
  const padB = 34;

  const vals = points.map((p) => p.equity);
  let minV = Math.min(...vals);
  let maxV = Math.max(...vals);
  if (Math.abs(maxV - minV) < 1e-6) {
    minV -= 10;
    maxV += 10;
  } else {
    const margin = (maxV - minV) * 0.16;
    minV -= margin;
    maxV += margin;
  }

  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const xAt = (i) => padL + (i / (points.length - 1)) * plotW;
  const yAt = (v) => padT + ((maxV - v) / (maxV - minV)) * plotH;

  const baselineY = yAt(startingCash);
  const polyPoints = points.map((p, i) => `${xAt(i).toFixed(1)},${yAt(p.equity).toFixed(1)}`).join(" ");
  const areaPoints = `${xAt(0).toFixed(1)},${(padT + plotH).toFixed(1)} ${polyPoints} ${xAt(points.length - 1).toFixed(1)},${(padT + plotH).toFixed(1)}`;

  const circles = points
    .map((p, i) => {
      const cx = xAt(i).toFixed(1);
      const cy = yAt(p.equity).toFixed(1);
      return `
        <g>
          <circle cx="${cx}" cy="${cy}" r="4.5" fill="#f97316" stroke="#090b10" stroke-width="2">
            <title>${p.label}: ₹${p.equity.toFixed(2)}</title>
          </circle>
          <text x="${cx}" y="${(height - 10).toFixed(1)}" text-anchor="middle" fill="#94a3b8" font-size="11" font-family="monospace">${p.label}</text>
          <text x="${cx}" y="${(Number(cy) - 10).toFixed(1)}" text-anchor="middle" fill="#f3f4f6" font-size="10.5" font-family="monospace">${p.equity.toFixed(2)}</text>
        </g>
      `;
    })
    .join("");

  els.chartContainer.innerHTML = `
    <svg class="chart-svg" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none">
      <defs>
        <linearGradient id="eqFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#f97316" stop-opacity="0.32" />
          <stop offset="100%" stop-color="#f97316" stop-opacity="0.0" />
        </linearGradient>
      </defs>
      <line x1="${padL}" y1="${padT}" x2="${width - padR}" y2="${padT}" stroke="#232a3b" stroke-dasharray="3 3" />
      <line x1="${padL}" y1="${baselineY.toFixed(1)}" x2="${width - padR}" y2="${baselineY.toFixed(1)}" stroke="#475569" stroke-dasharray="5 4" />
      <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="#232a3b" />
      <text x="${padL - 8}" y="${padT + 4}" text-anchor="end" fill="#94a3b8" font-size="11" font-family="monospace">${maxV.toFixed(0)}</text>
      <text x="${padL - 8}" y="${baselineY.toFixed(1)}" text-anchor="end" fill="#cbd5e1" font-size="11" font-family="monospace">${startingCash.toFixed(0)}</text>
      <text x="${padL - 8}" y="${padT + plotH}" text-anchor="end" fill="#94a3b8" font-size="11" font-family="monospace">${minV.toFixed(0)}</text>
      <polygon points="${areaPoints}" fill="url(#eqFill)" />
      <polyline points="${polyPoints}" fill="none" stroke="#f97316" stroke-width="2.5" stroke-linejoin="round" />
      ${circles}
    </svg>
  `;
}

function renderBacktestResult(data, startingCash) {
  els.backtestAlert.classList.add("hidden");
  state.lastLines = data.lines || [];

  const m = data.metrics;
  els.kpiEquity.textContent = fmtCurrency(m.final_equity);
  if (data.formula_equity !== null) {
    const matches = Math.abs(data.formula_equity - m.final_equity) < 0.01;
    els.kpiEquitySub.textContent = matches
      ? `Formula check: ${fmtCurrency(data.formula_equity)} (exact)`
      : `Formula: ${fmtCurrency(data.formula_equity)}`;
  } else {
    els.kpiEquitySub.textContent = "Rule B (dynamic target)";
  }

  els.kpiReturn.textContent = `${fmtSigned(m.total_return_pct, "%")}`;
  els.kpiReturn.className = `kpi-value ${m.total_return_pct >= 0 ? "pos" : "neg"}`;
  els.kpiStockReturn.textContent = `Stock: ${fmtSigned(m.stock_return_pct, "%")} · Net ${fmtSigned(m.net_profit)}`;

  els.kpiFees.textContent = fmtCurrency(m.total_fees);
  els.kpiDrawdown.textContent = `-${m.max_drawdown_pct.toFixed(2)}%`;
  els.kpiDrawdownSub.textContent = `Drop: ${fmtCurrency(m.max_drawdown_abs)}`;

  const badges = [];
  const modeLabel =
    data.rule_mode === "rule_a"
      ? "Rule A · Fixed Days"
      : data.rule_mode === "rule_b"
      ? "Rule B · SMA Threshold"
      : "Momentum · Causal Lookback";
  badges.push(`<span class="badge accent">${modeLabel}</span>`);
  if (data.parity_verified === true) {
    badges.push(`<span class="badge pass">Python &amp; C++17: 0-Diff Parity</span>`);
  } else if (data.parity_verified === false) {
    badges.push(`<span class="badge fail">Python vs C++ Mismatch</span>`);
  } else {
    badges.push(`<span class="badge">Engine: ${escapeHtml(data.engine)}</span>`);
  }
  if (data.formula_equity !== null && Math.abs(data.formula_equity - m.final_equity) < 0.01) {
    badges.push(`<span class="badge pass">Formula C + n(S-B) - fees Verified</span>`);
  }
  els.verificationBadges.innerHTML = badges.join("");

  renderEquityChart(startingCash, data.rows);

  els.ledgerBody.innerHTML = data.rows
    .map((r) => {
      const tradeClass = r.trade > 0 ? "pos" : r.trade < 0 ? "neg" : "";
      const simStr = r.simple_pct === null ? "NA" : fmtSigned(r.simple_pct, "%");
      const logStr = r.log_pct === null ? "NA" : fmtSigned(r.log_pct, "%");
      const simClass = r.simple_pct === null ? "muted" : r.simple_pct >= 0 ? "pos" : "neg";
      return `
        <tr>
          <td><code>${escapeHtml(r.date)}</code></td>
          <td class="num">${r.open.toFixed(2)}</td>
          <td class="num">${r.close.toFixed(2)}</td>
          <td class="num ${tradeClass}">${r.trade > 0 ? "+" + r.trade : r.trade}</td>
          <td class="num">${r.shares}</td>
          <td class="num">${r.fee.toFixed(2)}</td>
          <td class="num">${r.cash.toFixed(2)}</td>
          <td class="num"><strong>${r.equity.toFixed(2)}</strong></td>
          <td class="num ${simClass}">${simStr}</td>
          <td class="num ${simClass}">${logStr}</td>
          <td class="muted">${escapeHtml(r.signal)}</td>
        </tr>
      `;
    })
    .join("");

  const bStock = m.biggest_stock_move;
  const bAcct = m.biggest_account_change;
  const reason =
    bAcct.trade > 0
      ? `bought ${bAcct.trade} shares at the open and valued at day's close (net of buy fee)`
      : bAcct.trade < 0
      ? `sold ${-bAcct.trade} shares at the open (net of sell fee)`
      : `price movement on held shares with zero trades`;

  els.threeLineSummary.innerHTML = `
    <li><strong>Stock's biggest daily move:</strong> <code>${escapeHtml(bStock.date)}</code> (${fmtSigned(bStock.pct, "%")}).</li>
    <li><strong>Account's biggest daily change:</strong> <code>${escapeHtml(bAcct.date)}</code> (${fmtSigned(bAcct.delta)} / ${fmtSigned(bAcct.pct, "%")}) — ${reason}.</li>
    <li><strong>Total fees paid:</strong> ${fmtCurrency(m.total_fees)}.</li>
  `;
  els.rawOutputBox.textContent = data.lines.join("\n");
}

async function runBacktest() {
  const ruleMode = els.ruleMode.value;
  const startingCash =
    ruleMode === "rule_a" ? Number(els.startingCash.value) : Number(els.bStartingCash.value);

  const payload = {
    dataset: els.datasetSelect.value,
    custom_csv: els.datasetSelect.value === "custom" ? els.csvInput.value : null,
    engine: ruleMode === "rule_a" ? els.engineSelect.value : "python",
    rule_mode: ruleMode,
    starting_cash: startingCash,
    buy_day: Number(els.buyDay.value),
    sell_day: Number(els.sellDay.value),
    shares: Number(els.sharesInput.value),
    fee_rate: Number(els.feeRate.value),
    slippage_bps: Number(els.slippageBps.value),
    target_shares: Number(els.bTargetShares.value),
    window: Number(els.bWindow.value),
    threshold_pct: Number(els.bThreshold.value),
  };

  els.runBacktestBtn.disabled = true;
  els.runBacktestBtn.textContent = "Running...";
  try {
    const resp = await fetch("/api/backtest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await resp.json();
    if (!resp.ok) {
      els.backtestAlert.textContent = body.detail || "Backtest failed";
      els.backtestAlert.classList.remove("hidden");
      return;
    }
    renderBacktestResult(body, startingCash);
  } catch (err) {
    els.backtestAlert.textContent = `Network error: ${err.message}`;
    els.backtestAlert.classList.remove("hidden");
  } finally {
    els.runBacktestBtn.disabled = false;
    els.runBacktestBtn.textContent = "Run Backtest";
  }
}

async function runValidation() {
  els.runValidationBtn.disabled = true;
  els.runValidationBtn.textContent = "Running...";
  try {
    const resp = await fetch("/api/validate", { method: "POST" });
    const data = await resp.json();
    state.validationLoaded = true;
    els.validationBadge.textContent = data.all_passed ? "ALL PASSED" : "CHECK FAILURES";
    els.validationBadge.className = `badge ${data.all_passed ? "pass" : "fail"}`;

    els.validationBody.innerHTML = data.results
      .map(
        (row) => `
        <tr>
          <td><code>${escapeHtml(row.id)}</code></td>
          <td>${escapeHtml(row.name)}</td>
          <td class="muted">${escapeHtml(row.expected)}</td>
          <td><code>${escapeHtml(row.python)}</code></td>
          <td><code>${escapeHtml(row.cpp)}</code></td>
          <td><span class="badge ${row.passed ? "pass" : "fail"}">${row.passed ? "PASS" : "FAIL"}</span></td>
        </tr>
      `
      )
      .join("");
  } finally {
    els.runValidationBtn.disabled = false;
    els.runValidationBtn.textContent = "Run All Validation Tests";
  }
}

function renderSelectedCompanies(filterText = "") {
  const q = filterText.trim().toLowerCase();
  const filtered = state.selectedCompanies.filter(
    (item) =>
      !q ||
      item.symbol.toLowerCase().includes(q) ||
      item.company_name.toLowerCase().includes(q) ||
      item.industry.toLowerCase().includes(q)
  );
  els.selectedBody.innerHTML = filtered
    .map(
      (item, idx) => `
      <tr class="${item.symbol === "SUNPHARMA" ? "highlight-row" : ""}">
        <td class="num">${idx + 1}</td>
        <td><code>${escapeHtml(item.symbol)}</code></td>
        <td>${escapeHtml(item.company_name)}</td>
        <td class="muted">${escapeHtml(item.industry)}</td>
        <td><code>${escapeHtml(item.isin_code)}</code></td>
      </tr>
    `
    )
    .join("");
}

async function runUniverseSample() {
  els.runSampleBtn.disabled = true;
  els.runSampleBtn.textContent = "Sampling...";
  try {
    const resp = await fetch("/api/universe/sample", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        seed: Number(els.universeSeed.value),
        sample_size: Number(els.universeSize.value),
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      alert(data.detail || "Sampling failed");
      return;
    }
    state.universeLoaded = true;
    state.selectedCompanies = data.selected;
    els.universeMeta.textContent = `Seed ${data.seed} · ${data.sample_size} selected from ${data.total_constituents} across ${data.sector_count} sectors · Zero manual swaps`;

    const maxPct = Math.max(...data.allocations.map((a) => Math.max(a.total_pct, a.selected_pct)));
    els.sectorBody.innerHTML = data.allocations
      .map(
        (a) => `
        <tr>
          <td>${escapeHtml(a.industry)}</td>
          <td class="num">${a.total_count}</td>
          <td class="num">${a.total_pct.toFixed(2)}%</td>
          <td class="num">${a.exact_quota.toFixed(2)}</td>
          <td class="num"><strong>${a.selected_count}</strong></td>
          <td class="num">${a.selected_pct.toFixed(2)}%</td>
          <td>
            <div class="bar-track" title="Sample ${a.selected_pct.toFixed(2)}% vs Universe ${a.total_pct.toFixed(2)}%">
              <div class="bar-fill" style="width:${((a.selected_pct / maxPct) * 100).toFixed(1)}%"></div>
            </div>
          </td>
        </tr>
      `
      )
      .join("");

    renderSelectedCompanies(els.universeFilter.value);
  } finally {
    els.runSampleBtn.disabled = false;
    els.runSampleBtn.textContent = "Run Stratified Sample";
  }
}

async function init() {
  const resp = await fetch("/api/datasets");
  const data = await resp.json();
  state.datasets = data.datasets;

  const applyPreset = (key) => {
    const preset = state.datasets[key];
    if (!preset) return;
    els.csvInput.value = preset.csv.trim();
    els.startingCash.value = preset.defaults.starting_cash;
    els.bStartingCash.value = preset.defaults.starting_cash;
    els.buyDay.value = preset.defaults.buy_day;
    els.sellDay.value = preset.defaults.sell_day;
    els.sharesInput.value = preset.defaults.shares;
    els.feeRate.value = preset.defaults.fee_rate;
  };

  applyPreset("sunpharma");

  els.tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  els.datasetSelect.addEventListener("change", () => {
    const val = els.datasetSelect.value;
    if (val !== "custom") {
      applyPreset(val);
    }
    runBacktest();
  });

  els.csvInput.addEventListener("input", () => {
    els.datasetSelect.value = "custom";
  });

  els.ruleMode.addEventListener("change", () => {
    const isRuleA = els.ruleMode.value === "rule_a";
    els.ruleAControls.classList.toggle("hidden", !isRuleA);
    els.ruleBControls.classList.toggle("hidden", isRuleA);
    runBacktest();
  });

  els.runBacktestBtn.addEventListener("click", runBacktest);

  els.downloadActualBtn.addEventListener("click", () => {
    if (!state.lastLines.length) return;
    const blob = new Blob([state.lastLines.join("\n") + "\n"], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "actual.txt";
    link.click();
    URL.revokeObjectURL(url);
  });

  els.runValidationBtn.addEventListener("click", runValidation);
  els.runSampleBtn.addEventListener("click", runUniverseSample);
  els.universeFilter.addEventListener("input", (e) => renderSelectedCompanies(e.target.value));
  els.runAnalyticsBtn.addEventListener("click", runAnalyticsExperiment);
  els.runObBtn.addEventListener("click", runOrderBook);
  els.obPreset.addEventListener("change", () => {
    const key = els.obPreset.value;
    if (key !== "custom" && state.obPresets[key]) {
      els.obOrders.value = state.obPresets[key].orders.trim();
      runOrderBook();
    }
  });
  els.obOrders.addEventListener("input", () => {
    els.obPreset.value = "custom";
  });
  els.refreshCatalogBtn.addEventListener("click", async () => {
    await fetch("/api/data/refresh", { method: "POST" });
    await loadCatalog();
  });

  await runBacktest();
}

async function loadCatalog() {
  const resp = await fetch("/api/data/catalog");
  const data = await resp.json();
  state.catalogLoaded = true;

  els.anDataset.innerHTML = data.datasets
    .map(
      (d) => `<option value="${escapeHtml(d.dataset_id)}">${escapeHtml(d.dataset_id)} (v${d.version} · ${escapeHtml(d.symbols.join(","))})</option>`
    )
    .join("");

  els.catalogBody.innerHTML = data.datasets
    .map((d) => {
      const missingMap = d.quality_report?.missing_weekdays_by_symbol || {};
      const missingCount = Object.values(missingMap).reduce((acc, arr) => acc + arr.length, 0);
      return `
        <tr>
          <td><code>${escapeHtml(d.dataset_id)}</code></td>
          <td class="num">v${d.version}</td>
          <td>${escapeHtml(d.symbols.join(", "))}</td>
          <td><code>${escapeHtml(d.start_date)} .. ${escapeHtml(d.end_date)}</code></td>
          <td class="num">${d.row_count}</td>
          <td><span class="badge ${missingCount === 0 ? "pass" : "accent"}">${missingCount === 0 ? "0 gaps" : `${missingCount} weekday gap(s)`}</span></td>
          <td><code>${escapeHtml(d.parquet_path)}</code></td>
          <td><code>${escapeHtml(d.sha256.slice(0, 12))}…</code></td>
          <td class="muted">${escapeHtml(d.retrieved_at_utc)}</td>
        </tr>
      `;
    })
    .join("");
}

async function loadExperiments() {
  const resp = await fetch("/api/experiments");
  const data = await resp.json();
  els.experimentsBody.innerHTML = data.experiments
    .map((e) => {
      const ci = e.sharpe_ci;
      const ciText = ci ? `${ci.point_estimate.toFixed(2)} [${ci.lower_bound.toFixed(2)}, ${ci.upper_bound.toFixed(2)}]` : "—";
      const totalCost = (e.metrics.total_fees || 0) + (e.metrics.total_slippage || 0);
      return `
        <tr>
          <td><code>${escapeHtml(e.experiment_id)}</code></td>
          <td><code>${escapeHtml(e.dataset_id)} v${e.dataset_version}</code></td>
          <td>${escapeHtml(e.strategy_name)}</td>
          <td class="num">${fmtCurrency(e.metrics.final_equity)}</td>
          <td class="num">${ciText}</td>
          <td class="num neg">-${Number(e.metrics.max_drawdown_pct).toFixed(2)}%</td>
          <td class="num">${fmtCurrency(totalCost)}</td>
        </tr>
      `;
    })
    .join("");
}

async function runAnalyticsExperiment() {
  els.anAlert.classList.add("hidden");
  els.runAnalyticsBtn.disabled = true;
  els.runAnalyticsBtn.textContent = "Computing...";
  try {
    const resp = await fetch("/api/analytics/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dataset_id: els.anDataset.value || "sunpharma_dec2026",
        strategy: els.anStrategy.value,
        starting_cash: Number(els.anCash.value),
        target_shares: Number(els.anShares.value),
        window: Number(els.anWindow.value),
        slippage_bps: Number(els.anSlippage.value),
        seed: Number(els.anSeed.value),
        n_bootstrap: Number(els.anNboot.value),
        block_size: Number(els.anBlock.value),
        log_experiment: true,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      els.anAlert.textContent = data.detail || "Experiment failed";
      els.anAlert.classList.remove("hidden");
      return;
    }

    const m = data.metrics;
    const ci = data.sharpe_ci;
    els.anAnnRet.textContent = fmtSigned(m.annualized_return_pct, "%");
    els.anAnnRet.className = `kpi-value ${m.annualized_return_pct >= 0 ? "pos" : "neg"}`;
    els.anTotRet.textContent = `Total: ${fmtSigned(m.total_return_pct, "%")} · Final ${fmtCurrency(m.final_equity)}`;

    els.anSharpe.textContent = ci.point_estimate.toFixed(2);
    els.anSharpeCi.textContent = `95% CI: [${ci.lower_bound.toFixed(2)}, ${ci.upper_bound.toFixed(2)}]`;
    els.anVol.textContent = `${m.annualized_volatility_pct.toFixed(2)}%`;
    els.anTurnover.textContent = `Turnover: ${m.turnover.toFixed(2)}x`;
    els.anWinrate.textContent = `${m.win_rate_pct.toFixed(1)}% (${m.num_trades} fills)`;
    els.anCosts.textContent = `Fees ${fmtCurrency(m.total_fees)} + Slip ${fmtCurrency(m.total_slippage)}`;

    els.anExpBadge.textContent = data.experiment_id || "Logged";
    els.anExpBadge.className = "badge pass";
    els.anNote.textContent = ci.note || `Circular block bootstrap (n=${ci.n_observations}, block=${ci.block_size}, draws=${ci.n_bootstrap}, seed=${ci.seed}).`;
    els.anFigureBox.innerHTML = `<img src="${escapeHtml(data.figure_url)}?t=${Date.now()}" alt="Singularity Tear Sheet" />`;

    await loadExperiments();
  } finally {
    els.runAnalyticsBtn.disabled = false;
    els.runAnalyticsBtn.textContent = "Run & Log Experiment";
  }
}

async function initAnalyticsTab() {
  state.analyticsLoaded = true;
  if (!state.catalogLoaded) {
    await loadCatalog();
  }
  await loadExperiments();
  await runAnalyticsExperiment();
}

async function initOrderBookTab() {
  state.orderbookLoaded = true;
  const resp = await fetch("/api/orderbook/presets");
  const data = await resp.json();
  state.obPresets = data.presets;
  els.obPreset.innerHTML =
    Object.entries(data.presets)
      .map(([k, v]) => `<option value="${escapeHtml(k)}">${escapeHtml(v.label)}</option>`)
      .join("") + `<option value="custom">Custom Orders</option>`;
  els.obPreset.value = "main";
  els.obOrders.value = data.presets.main.orders.trim();
  await runOrderBook();
}

async function runOrderBook() {
  els.obAlert.classList.add("hidden");
  els.runObBtn.disabled = true;
  els.runObBtn.textContent = "Matching...";
  try {
    const presetKey = els.obPreset.value === "custom" ? null : els.obPreset.value;
    const resp = await fetch("/api/orderbook/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        orders_text: els.obOrders.value,
        preset_id: presetKey,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      els.obAlert.textContent = data.detail || "Order book error";
      els.obAlert.classList.remove("hidden");
      return;
    }

    const badges = [];
    badges.push(
      data.parity_verified
        ? `<span class="badge pass">Python &amp; C++17: 0-Diff Parity</span>`
        : `<span class="badge fail">Parity Mismatch</span>`
    );
    if (data.matches_expected === true) {
      badges.push(`<span class="badge pass">Matches expected.txt</span>`);
    } else if (data.matches_expected === false) {
      badges.push(`<span class="badge fail">Differs from expected.txt</span>`);
    }
    els.obBadges.innerHTML = badges.join("");

    const s = data.snapshot;
    const t = data.totals;
    els.obTop.textContent = `${s.best_bid ?? "—"} / ${s.best_ask ?? "—"}`;
    els.obSpread.textContent =
      s.spread !== null ? `Spread: ₹${s.spread} · Mid: ₹${s.mid_price.toFixed(1)}` : "One or both sides empty";
    els.obShares.textContent = String(t.shares_traded);
    els.obFills.textContent = `${t.fill_count} fill(s)`;
    els.obMoney.textContent = `₹${t.money_traded.toLocaleString("en-IN")}`;
    els.obAvg.textContent = t.avg_price !== null ? `Avg: ₹${t.avg_price.toFixed(2)}/sh` : "No fills";
    els.obOpenCount.textContent = String(s.open_orders.length);

    const depthRows = [];
    for (const lvl of [...s.asks].reverse()) {
      depthRows.push(
        `<tr><td class="neg">ASK</td><td class="num">${lvl.price_ticks}</td><td class="num">${lvl.total_qty}</td><td class="num">${lvl.order_count}</td></tr>`
      );
    }
    for (const lvl of s.bids) {
      depthRows.push(
        `<tr><td class="pos">BID</td><td class="num">${lvl.price_ticks}</td><td class="num">${lvl.total_qty}</td><td class="num">${lvl.order_count}</td></tr>`
      );
    }
    els.obDepthBody.innerHTML =
      depthRows.join("") || `<tr><td colspan="4" class="muted">Book is empty</td></tr>`;
    els.obOutputBox.textContent = data.lines.join("\n");
  } finally {
    els.runObBtn.disabled = false;
    els.runObBtn.textContent = "Run Matching Engine";
  }
}

init();

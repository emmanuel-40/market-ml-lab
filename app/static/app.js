/* Market ML Lab - dashboard logic (vanilla JS + lightweight-charts v4) */

const API = "/api/v1";
const POLL_MS = 30_000;

const $ = (id) => document.getElementById(id);

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const state = {
  runId: null,
  updatedAt: null,
  data: null,
  runsSignature: "",
  price: null,
  equity: null,
  observers: [],
  prevStats: {},
  refreshing: false,
};

const pct = (value, digits = 2) => `${(value * 100).toFixed(digits)}%`;
const signedPct = (value) => `${value >= 0 ? "+" : ""}${(value * 100).toFixed(2)}%`;
const valueClass = (value, neutral = 0) =>
  value > neutral ? "pos" : value < neutral ? "neg" : "";
const toSec = (iso) => Math.floor(new Date(iso).getTime() / 1000);
const shortDate = (iso) => new Date(iso).toISOString().slice(0, 10);
const shortTime = (iso) =>
  new Date(iso).toISOString().slice(5, 16).replace("T", " ");

const REASON_LABEL = {
  stop_loss: "STOP",
  take_profit: "TP",
  close: "CLOSE",
  max_hold: "TIME",
};

function secondsFor(timeframe) {
  return (
    { "1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400 }[
      timeframe
    ] || 3600
  );
}

async function fetchJson(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body && body.message) detail = body.message;
    } catch {
      // keep the status text
    }
    throw new Error(detail);
  }
  return response.json();
}

function statCard(label, value, className = "", hint = "") {
  const card = document.createElement("div");
  card.className = "stat";

  const labelEl = document.createElement("div");
  labelEl.className = "stat-label";
  labelEl.textContent = label;

  const valueEl = document.createElement("div");
  valueEl.className = `stat-value ${className}`.trim();
  valueEl.textContent = value;

  card.append(labelEl, valueEl);

  if (hint) {
    const hintEl = document.createElement("div");
    hintEl.className = "stat-hint";
    hintEl.textContent = hint;
    card.append(hintEl);
  }
  return card;
}

function winRateHint(stats, previous) {
  if (!previous) return "after costs";
  const delta = (stats.win_rate - previous.win_rate) * 100;
  if (Math.abs(delta) < 0.005) return "after costs";
  return `${delta > 0 ? "▲" : "▼"} ${Math.abs(delta).toFixed(2)} pp vs previous load`;
}

function renderStats(data) {
  const stats = data.stats;
  const previous = state.prevStats[data.run_id];
  const container = $("stats");
  container.replaceChildren();

  const pf =
    stats.profit_factor == null
      ? "∞"
      : Number(stats.profit_factor).toFixed(2);

  container.append(
    statCard("Trades", stats.trades, "", `${stats.wins} wins / ${stats.losses} losses`),
    statCard(
      "Win rate",
      pct(stats.win_rate),
      valueClass(stats.win_rate - 0.5),
      winRateHint(stats, previous),
    ),
    statCard(
      "Return",
      signedPct(stats.total_return),
      valueClass(stats.total_return),
      `${money.format(stats.final_equity)} final`,
    ),
    statCard(
      "Buy & hold",
      signedPct(stats.buy_hold_return),
      valueClass(stats.buy_hold_return),
      "same period",
    ),
    statCard("Max drawdown", pct(stats.max_drawdown), "neg", "peak to trough"),
    statCard("Profit factor", pf, valueClass((stats.profit_factor ?? 1) - 1), "above 1 = profit"),
    statCard(
      "Fees paid",
      money.format(stats.fees_paid),
      "neg",
      `${(stats.fee_rate * 10000).toFixed(0)} bps/side`,
    ),
    statCard(
      "Kill switch",
      stats.killed ? "Triggered" : "Not hit",
      stats.killed ? "neg" : "pos",
      "stops new trades at 10% DD",
    ),
  );
}

function renderMeta(data) {
  const meta = data.meta;
  $("demo-title").textContent = meta.title;
  $("subtitle").textContent = `${meta.symbol} ${meta.timeframe} · paper-trading demo`;
  $("meta-line").textContent =
    `${meta.symbol} · ${meta.timeframe} · test ${shortDate(meta.test_start)} → ` +
    `${shortDate(meta.test_end)} · source: ${meta.source}`;
  $("updated").textContent = `Snapshot updated ${shortTime(data.updated_at)} UTC · run ${data.run_id}`;
  $("note").textContent = meta.note;
  $("disclaimer").textContent = meta.disclaimer;

  const integrity = $("integrity");
  if (data.integrity) {
    integrity.hidden = false;
    integrity.textContent = data.integrity.ok ? "Stats verified" : "Stats recomputed";
    integrity.className = `pill ${data.integrity.ok ? "pill-ok" : "pill-warn"}`;
    integrity.title = data.integrity.ok
      ? "Stored metrics match the values recomputed from the trade log."
      : `Recomputed: ${Object.keys(data.integrity.differences).join(", ")}`;
  }
}

function chartOptions(element, height) {
  return {
    width: element.clientWidth || 900,
    height: height || element.clientHeight || 400,
    layout: {
      background: { type: "solid", color: "#0e1627" },
      textColor: "#94a3b8",
      fontFamily:
        'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
    },
    grid: {
      vertLines: { color: "rgba(148, 163, 184, 0.07)" },
      horzLines: { color: "rgba(148, 163, 184, 0.07)" },
    },
    rightPriceScale: { borderColor: "rgba(148, 163, 184, 0.18)" },
    timeScale: {
      borderColor: "rgba(148, 163, 184, 0.18)",
      timeVisible: true,
      secondsVisible: false,
    },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  };
}

function trackChart(chart, element) {
  const observer = new ResizeObserver(() => {
    chart.applyOptions({ width: element.clientWidth, height: element.clientHeight });
  });
  observer.observe(element);
  state.observers.push(observer);
}

function buildPriceChart(data) {
  const element = $("price-chart");
  const chart = LightweightCharts.createChart(element, chartOptions(element, element.clientHeight));

  const series = chart.addCandlestickSeries({
    upColor: "#22c55e",
    downColor: "#ef4444",
    borderVisible: false,
    wickUpColor: "#22c55e",
    wickDownColor: "#ef4444",
  });

  series.setData(
    data.candles.map((candle) => ({
      time: candle.time,
      open: candle.open,
      high: candle.high,
      low: candle.low,
      close: candle.close,
    })),
  );

  const markers = [];
  data.trades.forEach((trade, index) => {
    markers.push({
      time: toSec(trade.entry_time),
      position: "belowBar",
      shape: "arrowUp",
      color: "#22c55e",
      text: `BUY ${index + 1}`,
    });

    markers.push({
      time: toSec(trade.exit_time),
      position: "aboveBar",
      shape: "arrowDown",
      color: trade.net_return > 0 ? "#22c55e" : "#ef4444",
      text: `${REASON_LABEL[trade.exit_reason] || trade.exit_reason} ${signedPct(
        trade.net_return,
      )}`,
    });
  });

  markers.sort((a, b) => a.time - b.time);
  series.setMarkers(markers);
  chart.timeScale().fitContent();
  trackChart(chart, element);

  return { chart, series };
}

function buildEquityChart(data) {
  const element = $("equity-chart");
  const chart = LightweightCharts.createChart(element, chartOptions(element, element.clientHeight));

  const strategy = chart.addLineSeries({
    color: "#22c55e",
    lineWidth: 2,
    priceLineVisible: false,
    lastValueVisible: true,
  });

  const buyHold = chart.addLineSeries({
    color: "#94a3b8",
    lineWidth: 1,
    lineStyle: LightweightCharts.LineStyle.Dashed,
    priceLineVisible: false,
    lastValueVisible: true,
  });

  strategy.setData(data.equity.map((point) => ({ time: point.time, value: point.strategy })));
  buyHold.setData(data.equity.map((point) => ({ time: point.time, value: point.buy_hold })));
  chart.timeScale().fitContent();
  trackChart(chart, element);

  return { chart, strategy, buyHold };
}

function destroyCharts() {
  state.observers.forEach((observer) => observer.disconnect());
  state.observers = [];
  if (state.price) {
    state.price.chart.remove();
    state.price = null;
  }
  if (state.equity) {
    state.equity.chart.remove();
    state.equity = null;
  }
}

function renderCharts(data) {
  destroyCharts();
  state.price = buildPriceChart(data);
  state.equity = buildEquityChart(data);
}

function zoomToTrade(trade) {
  if (!state.price || !state.data) return;
  const seconds = secondsFor(state.data.meta.timeframe);
  const from = toSec(trade.entry_time) - 30 * seconds;
  const to = toSec(trade.exit_time) + 30 * seconds;
  state.price.chart.timeScale().setVisibleRange({ from, to });
}

function renderTrades(data) {
  const body = $("trades-body");
  const fragment = document.createDocumentFragment();
  const thresholdText =
    data.stats.threshold == null
      ? ""
      : ` · confidence threshold ${data.stats.threshold.toFixed(2)}`;

  $("trade-count").textContent =
    `${data.trades.length} trades${thresholdText} · click a row to zoom the chart`;

  data.trades.forEach((trade, index) => {
    const row = document.createElement("tr");
    row.className = trade.net_return > 0 ? "row-pos" : "row-neg";
    row.title = "Click to zoom to this trade";

    const cells = [
      index + 1,
      shortTime(trade.entry_time),
      shortTime(trade.exit_time),
      trade.signal_prob == null ? "-" : trade.signal_prob.toFixed(3),
      money.format(trade.entry_price),
      money.format(trade.exit_price),
      (REASON_LABEL[trade.exit_reason] || trade.exit_reason).toLowerCase(),
      signedPct(trade.net_return),
      money.format(trade.equity_after),
    ];

    cells.forEach((value, cellIndex) => {
      const cell = document.createElement("td");
      if ([3, 4, 5, 7, 8].includes(cellIndex)) cell.className = "num";
      cell.textContent = value;
      row.append(cell);
    });

    row.addEventListener("click", () => zoomToTrade(trade));
    fragment.append(row);
  });

  body.replaceChildren(fragment);
}

function renderRunSelect(runs, selectedId) {
  const select = $("run-select");
  const signature = runs
    .map((run) => `${run.run_id}:${run.updated_at}:${run.stats.win_rate}`)
    .join("|");

  if (runs.length <= 1) {
    select.hidden = true;
    select.replaceChildren();
    state.runsSignature = "";
    return;
  }

  select.hidden = false;
  if (signature === state.runsSignature && select.options.length === runs.length) {
    select.value = selectedId || select.value;
    return;
  }

  const fragment = document.createDocumentFragment();
  runs.forEach((run) => {
    const option = document.createElement("option");
    option.value = run.run_id;
    option.textContent = `${run.meta.title} · ${run.meta.timeframe}`;
    option.selected = run.run_id === selectedId;
    fragment.append(option);
  });

  select.replaceChildren(fragment);
  select.value = selectedId || runs[0].run_id;
  state.runsSignature = signature;
}

async function loadRun(runId) {
  const data = await fetchJson(`${API}/runs/${encodeURIComponent(runId)}`);
  state.runId = runId;
  state.data = data;

  renderMeta(data);
  renderStats(data);
  renderCharts(data);
  renderTrades(data);

  state.prevStats[runId] = data.stats;
  state.updatedAt = data.updated_at;

  if (location.hash !== `#run=${encodeURIComponent(runId)}`) {
    history.replaceState(null, "", `#run=${encodeURIComponent(runId)}`);
  }
}

async function refresh({ silent = false } = {}) {
  if (state.refreshing) return;
  state.refreshing = true;

  const button = $("btn-refresh");
  button.disabled = true;
  if (!silent) button.textContent = "Refreshing…";

  try {
    const list = await fetchJson(`${API}/runs`);
    const runs = list.runs || [];
    if (runs.length === 0) throw new Error("No snapshots available.");

    const exists = runs.some((run) => run.run_id === state.runId);
    const target = exists ? state.runId : list.default_run || runs[0].run_id;
    const summary = runs.find((run) => run.run_id === target);

    const changed =
      !state.data ||
      target !== state.runId ||
      summary.updated_at !== state.updatedAt ||
      summary.etag !== state.data?.etag;

    renderRunSelect(runs, target);
    if (changed) await loadRun(target);
  } finally {
    state.refreshing = false;
    button.disabled = false;
    button.textContent = "Refresh";
  }
}

function showError(error) {
  destroyCharts();
  const container = $("stats");
  container.replaceChildren();

  const box = document.createElement("div");
  box.className = "error";
  box.textContent = `Could not load the demo snapshot. ${error.message}`;
  container.append(box);

  $("trade-count").textContent = "";
  $("trades-body").replaceChildren();
  $("integrity").hidden = true;
}

async function init() {
  try {
    const list = await fetchJson(`${API}/runs`);
    const runs = list.runs || [];
    if (runs.length === 0) {
      throw new Error("No snapshots found. Run scripts/export_demo.py first.");
    }

    const fromHash = new URLSearchParams(location.hash.slice(1)).get("run");
    const ids = runs.map((run) => run.run_id);
    const target = ids.includes(fromHash) ? fromHash : list.default_run || ids[0];

    renderRunSelect(runs, target);
    await loadRun(target);

    $("btn-fit").addEventListener("click", () => {
      state.price?.chart.timeScale().fitContent();
      state.equity?.chart.timeScale().fitContent();
    });

    $("btn-first").addEventListener("click", () => {
      if (state.data?.trades?.length) zoomToTrade(state.data.trades[0]);
    });

    $("btn-refresh").addEventListener("click", () => refresh());

    $("run-select").addEventListener("change", (event) => {
      loadRun(event.target.value).catch(showError);
    });

    setInterval(() => {
      if (!document.hidden) refresh({ silent: true }).catch(() => {});
    }, POLL_MS);

    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) refresh({ silent: true }).catch(() => {});
    });
  } catch (error) {
    showError(error);
  }
}

init();

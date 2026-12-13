/* Market ML Lab - dashboard logic (vanilla JS + lightweight-charts v4) */

const $ = (id) => document.getElementById(id);

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const state = { data: null, price: null, equity: null };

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

function renderMeta(data) {
  const { meta } = data;
  $("demo-title").textContent = meta.title;
  $("subtitle").textContent = `${meta.symbol} ${meta.timeframe} · paper-trading demo`;
  $("meta-line").textContent =
    `${meta.symbol} · ${meta.timeframe} · test ${shortDate(meta.test_start)} → ` +
    `${shortDate(meta.test_end)} · source: ${meta.source}`;
  $("note").textContent = meta.note;
  $("disclaimer").textContent = meta.disclaimer;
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

function renderStats(stats) {
  const container = $("stats");
  container.replaceChildren();

  const pf = Number.isFinite(stats.profit_factor)
    ? stats.profit_factor.toFixed(2)
    : "∞";

  container.append(
    statCard("Trades", stats.trades, "", `${stats.wins} wins / ${stats.losses} losses`),
    statCard("Win rate", pct(stats.win_rate), valueClass(stats.win_rate - 0.5), "after costs"),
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
    statCard(
      "Max drawdown",
      pct(stats.max_drawdown),
      "neg",
      "peak to trough",
    ),
    statCard("Profit factor", pf, valueClass(stats.profit_factor - 1), "above 1 = profit"),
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
    const entry = toSec(trade.entry_time);
    const exit = toSec(trade.exit_time);

    markers.push({
      time: entry,
      position: "belowBar",
      shape: "arrowUp",
      color: "#22c55e",
      text: `BUY ${index + 1}`,
    });

    markers.push({
      time: exit,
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

  const observer = new ResizeObserver(() => {
    chart.applyOptions({ width: element.clientWidth, height: element.clientHeight });
  });
  observer.observe(element);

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

  const observer = new ResizeObserver(() => {
    chart.applyOptions({ width: element.clientWidth, height: element.clientHeight });
  });
  observer.observe(element);

  return { chart, strategy, buyHold };
}

function zoomToTrade(trade) {
  if (!state.price) return;
  const seconds = secondsFor(state.data.meta.timeframe);
  const from = toSec(trade.entry_time) - 30 * seconds;
  const to = toSec(trade.exit_time) + 30 * seconds;
  state.price.chart.timeScale().setVisibleRange({ from, to });
}

function renderTrades(data) {
  const body = $("trades-body");
  body.replaceChildren();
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
      trade.signal_prob == null ? "—" : trade.signal_prob.toFixed(3),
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
    body.append(row);
  });
}

function showError(error) {
  const container = $("stats");
  container.replaceChildren();
  const box = document.createElement("div");
  box.className = "error";
  box.textContent = `Could not load the demo snapshot. ${error.message}`;
  container.append(box);
}

async function init() {
  try {
    const response = await fetch("/api/demo");
    if (!response.ok) {
      const detail = await response.text();
      throw new Error(detail || `HTTP ${response.status}`);
    }

    const data = await response.json();
    state.data = data;

    renderMeta(data);
    renderStats(data.stats);
    state.price = buildPriceChart(data);
    state.equity = buildEquityChart(data);
    renderTrades(data);

    $("btn-fit").addEventListener("click", () => {
      state.price.chart.timeScale().fitContent();
      state.equity.chart.timeScale().fitContent();
    });

    $("btn-first").addEventListener("click", () => {
      if (data.trades.length > 0) zoomToTrade(data.trades[0]);
    });
  } catch (error) {
    showError(error);
  }
}

init();

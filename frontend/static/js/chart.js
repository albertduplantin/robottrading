/**
 * chart.js — Gestion des graphiques avec TradingView Lightweight Charts
 *
 * TradingView Lightweight Charts est une bibliothèque gratuite et open-source
 * qui génère des graphiques de trading professionnels dans le navigateur.
 */

// Instances des graphiques (gardées globalement pour les mettre à jour)
let mainChart = null;
let candleSeries = null;
let fastMaSeries = null;
let slowMaSeries = null;
let rsiChart = null;
let rsiSeries = null;
let rsiOverboughtLine = null;
let rsiOversoldLine = null;
let equityChart = null;
let equitySeries = null;

/**
 * Initialise le graphique de prix principal (bougies japonaises).
 * Ajoute aussi le graphique RSI en-dessous.
 */
function initMainChart(containerId = "chart-container", rsiContainerId = "rsi-chart-container") {
  const container = document.getElementById(containerId);
  if (!container) return;

  // Nettoyer les graphiques existants
  if (mainChart) { mainChart.remove(); mainChart = null; }

  // Créer le graphique principal
  mainChart = LightweightCharts.createChart(container, {
    layout: {
      background: { color: "#1c2128" },
      textColor: "#8b949e",
    },
    grid: {
      vertLines: { color: "#21262d" },
      horzLines: { color: "#21262d" },
    },
    crosshair: {
      mode: LightweightCharts.CrosshairMode.Normal,
    },
    rightPriceScale: {
      borderColor: "#30363d",
    },
    timeScale: {
      borderColor: "#30363d",
      timeVisible: true,
      secondsVisible: false,
    },
    width: container.clientWidth,
    height: container.clientHeight || 400,
  });

  // Série de bougies japonaises
  candleSeries = mainChart.addCandlestickSeries({
    upColor:   "#3fb950",
    downColor: "#f85149",
    borderUpColor:   "#3fb950",
    borderDownColor: "#f85149",
    wickUpColor:   "#3fb950",
    wickDownColor: "#f85149",
  });

  // Séries pour les moyennes mobiles
  fastMaSeries = mainChart.addLineSeries({
    color: "#58a6ff",
    lineWidth: 1.5,
    title: "MA Rapide",
    priceLineVisible: false,
  });

  slowMaSeries = mainChart.addLineSeries({
    color: "#d29922",
    lineWidth: 1.5,
    title: "MA Lente",
    priceLineVisible: false,
  });

  // Graphique RSI (panneau séparé en-dessous)
  const rsiContainer = document.getElementById(rsiContainerId);
  if (rsiContainer) {
    if (rsiChart) { rsiChart.remove(); rsiChart = null; }
    rsiChart = LightweightCharts.createChart(rsiContainer, {
      layout: {
        background: { color: "#1c2128" },
        textColor: "#8b949e",
      },
      grid: {
        vertLines: { color: "#21262d" },
        horzLines: { color: "#21262d" },
      },
      rightPriceScale: { borderColor: "#30363d" },
      timeScale: { borderColor: "#30363d", timeVisible: true },
      width: rsiContainer.clientWidth,
      height: rsiContainer.clientHeight || 150,
    });

    rsiSeries = rsiChart.addLineSeries({
      color: "#bc8cff",
      lineWidth: 2,
      title: "RSI",
      priceLineVisible: false,
    });

    // Lignes de référence 30 et 70
    rsiOverboughtLine = rsiChart.addLineSeries({
      color: "rgba(248,81,73,0.4)",
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      priceLineVisible: false,
      title: "Suracheté (70)",
    });

    rsiOversoldLine = rsiChart.addLineSeries({
      color: "rgba(63,185,80,0.4)",
      lineWidth: 1,
      lineStyle: LightweightCharts.LineStyle.Dashed,
      priceLineVisible: false,
      title: "Survendu (30)",
    });

    // Synchroniser le scroll entre les deux graphiques
    mainChart.timeScale().subscribeVisibleLogicalRangeChange(range => {
      if (range) rsiChart.timeScale().setVisibleLogicalRange(range);
    });
    rsiChart.timeScale().subscribeVisibleLogicalRangeChange(range => {
      if (range) mainChart.timeScale().setVisibleLogicalRange(range);
    });
  }

  // Adapter la taille au redimensionnement de la fenêtre
  window.addEventListener("resize", () => {
    if (mainChart) mainChart.applyOptions({ width: container.clientWidth });
    if (rsiChart && rsiContainer) rsiChart.applyOptions({ width: rsiContainer.clientWidth });
  });
}

/**
 * Met à jour le graphique avec de nouvelles bougies et indicateurs.
 */
function updateChart(candles, indicators = {}, overbought = 70, oversold = 30) {
  if (!candleSeries || !candles?.length) return;

  // Bougies
  candleSeries.setData(candles);

  // Moyennes mobiles sur le graphique principal
  const updateLineSeries = (series, data) => {
    if (!series) return;
    const clean = data
      ?.map((v, i) => v !== null ? { time: candles[i]?.time, value: v } : null)
      .filter(Boolean) || [];
    series.setData(clean);
  };

  updateLineSeries(fastMaSeries, indicators.ema_fast || indicators.sma_fast);
  updateLineSeries(slowMaSeries, indicators.ema_slow || indicators.sma_slow);

  // RSI
  if (rsiSeries && indicators.rsi) {
    const rsiData = indicators.rsi
      .map((v, i) => v !== null ? { time: candles[i]?.time, value: v } : null)
      .filter(Boolean);
    rsiSeries.setData(rsiData);

    // Lignes de référence sur toute la période
    if (rsiData.length > 0) {
      const first = rsiData[0].time;
      const last  = rsiData[rsiData.length - 1].time;
      rsiOverboughtLine?.setData([{ time: first, value: overbought }, { time: last, value: overbought }]);
      rsiOversoldLine?.setData([{ time: first, value: oversold }, { time: last, value: oversold }]);
    }
  }

  // Ajuster la vue
  mainChart?.timeScale().fitContent();
}

/**
 * Ajoute des marqueurs de trades sur le graphique (entrées/sorties).
 */
function addTradeMarkers(trades) {
  if (!candleSeries || !trades?.length) return;

  const markers = [];
  trades.forEach(trade => {
    // Entrée (achat)
    if (trade.entry_time) {
      markers.push({
        time: trade.entry_time,
        position: "belowBar",
        color: "#3fb950",
        shape: "arrowUp",
        text: `BUY ${formatPrice(trade.entry_price)}`,
      });
    }
    // Sortie (vente)
    if (trade.exit_time) {
      const isWin = trade.pnl > 0;
      markers.push({
        time: trade.exit_time,
        position: "aboveBar",
        color: isWin ? "#58a6ff" : "#f85149",
        shape: "arrowDown",
        text: `SELL ${formatPrice(trade.exit_price)} (${trade.pnl > 0 ? "+" : ""}${trade.pnl_pct?.toFixed(1)}%)`,
      });
    }
  });

  // Trier par temps (requis par Lightweight Charts)
  markers.sort((a, b) => a.time - b.time);
  candleSeries.setMarkers(markers);
}

/**
 * Initialise le graphique de la courbe d'équité (pour le backtester).
 */
function initEquityChart(containerId = "equity-chart-container") {
  const container = document.getElementById(containerId);
  if (!container) return;

  if (equityChart) { equityChart.remove(); equityChart = null; }

  equityChart = LightweightCharts.createChart(container, {
    layout: {
      background: { color: "#1c2128" },
      textColor: "#8b949e",
    },
    grid: {
      vertLines: { color: "#21262d" },
      horzLines: { color: "#21262d" },
    },
    rightPriceScale: { borderColor: "#30363d" },
    timeScale: { borderColor: "#30363d", timeVisible: true },
    width: container.clientWidth,
    height: container.clientHeight || 300,
  });

  equitySeries = equityChart.addAreaSeries({
    topColor:    "rgba(88,166,255,0.3)",
    bottomColor: "rgba(88,166,255,0.0)",
    lineColor:   "#58a6ff",
    lineWidth: 2,
    title: "Valeur du portefeuille",
  });

  window.addEventListener("resize", () => {
    if (equityChart) equityChart.applyOptions({ width: container.clientWidth });
  });
}

/**
 * Met à jour la courbe d'équité avec les données du backtest.
 */
function updateEquityChart(equityCurve, initialCapital) {
  if (!equitySeries || !equityCurve?.length) return;

  equitySeries.setData(equityCurve.map(p => ({
    time: p.time,
    value: p.value,
  })));

  // Ligne de référence = capital initial
  equityChart?.addLineSeries({
    color: "rgba(139,148,158,0.4)",
    lineWidth: 1,
    lineStyle: LightweightCharts.LineStyle.Dashed,
    priceLineVisible: false,
    title: "Capital initial",
  }).setData([
    { time: equityCurve[0].time, value: initialCapital },
    { time: equityCurve[equityCurve.length - 1].time, value: initialCapital },
  ]);

  equityChart?.timeScale().fitContent();
}

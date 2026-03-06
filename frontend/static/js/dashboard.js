/**
 * dashboard.js — Page Dashboard
 * Affiche le prix en temps réel, le graphique et le signal actuel.
 */

let dashboardLoaded = false;

async function loadDashboard() {
  if (dashboardLoaded) return;
  dashboardLoaded = true;

  // Initialiser le graphique
  initMainChart("chart-container", "rsi-chart-container");

  // Charger les données initiales
  await refreshDashboard();

  // Charger le contexte macro (ne bloque pas le reste)
  loadMacroContext();

  // Rafraîchir les indicateurs toutes les 30 secondes
  setInterval(refreshDashboard, 30_000);
  // Rafraîchir le macro toutes les 5 minutes
  setInterval(loadMacroContext, 300_000);
}

async function refreshDashboard() {
  try {
    // Charger les bougies
    const priceData = await api(`/api/prices/${encodeURIComponent(State.symbol)}?timeframe=${State.timeframe}&limit=200`);

    // Charger les indicateurs + signal
    const indicData = await api("/api/indicators", {
      method: "POST",
      body: JSON.stringify({
        symbol: State.symbol,
        timeframe: State.timeframe,
        limit: 200,
        strategy: State.strategy,
        params: State.strategyParams,
      }),
    });

    // Mettre à jour le graphique
    updateChart(priceData.candles, indicData.indicators);

    // Mettre à jour le signal
    renderSignal(indicData.signal, document.getElementById("dashboard-signal"));

  } catch (e) {
    console.error("Erreur dashboard:", e);
  }
}

function renderSignal(signal, container) {
  if (!container || !signal) return;

  const icons = { buy: "📈", sell: "📉", hold: "⏸️" };
  const labels = { buy: "ACHETER", sell: "VENDRE", hold: "ATTENDRE" };

  container.innerHTML = `
    <div class="signal-box ${signal.action}">
      <div class="signal-action">${icons[signal.action]} ${labels[signal.action]}</div>
      <div class="signal-reason">${signal.reason}</div>
      ${signal.strength !== undefined && signal.action !== "hold"
        ? `<div style="margin-top:10px;">
            Force du signal : <strong>${Math.round(signal.strength * 100)}%</strong>
           </div>`
        : ""}
    </div>`;
}

// Changement de symbole / timeframe depuis le dashboard
function onSymbolChange(value) {
  State.symbol = value;
  dashboardLoaded = false;
  connectWebSocket();
  loadDashboard();
}

function onTimeframeChange(value) {
  State.timeframe = value;
  dashboardLoaded = false;
  loadDashboard();
}

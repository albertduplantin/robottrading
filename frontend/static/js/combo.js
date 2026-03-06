/**
 * combo.js — Onglet Combinaison de Stratégies
 *
 * Permet de sélectionner plusieurs stratégies qui voteront ensemble.
 * Un consensus pondéré décide du signal final (buy / sell / hold).
 */

/**
 * Initialise l'onglet combo : remplit les checkboxes des stratégies.
 */
function initComboTab() {
  const container = document.getElementById("combo-strategy-checkboxes");
  if (!container || !State.strategies) return;

  // Exclure "combo" lui-même de la liste
  const available = Object.entries(State.strategies).filter(([k]) => k !== "combo");

  const defaultSelected = ["rsi", "macd", "supertrend"];

  container.innerHTML = available.map(([key, strat]) => {
    const checked = defaultSelected.includes(key) ? "checked" : "";
    return `
      <label style="display:flex; align-items:center; gap:10px; cursor:pointer; padding:6px 8px;
                    background:var(--bg-elevated); border-radius:6px; border:1px solid var(--border);">
        <input type="checkbox" value="${key}" ${checked}
               style="width:16px; height:16px; cursor:pointer;">
        <div>
          <div style="font-weight:600; font-size:13px;">${strat.name}</div>
          <div style="font-size:11px; color:var(--text-secondary);">${strat.description}</div>
        </div>
      </label>`;
  }).join("");
}

/**
 * Retourne les stratégies sélectionnées dans le combo tab.
 */
function getComboSelectedStrategies() {
  const checkboxes = document.querySelectorAll("#combo-strategy-checkboxes input[type=checkbox]");
  return Array.from(checkboxes)
    .filter(cb => cb.checked)
    .map(cb => cb.value);
}

/**
 * Lance un backtest de la stratégie combo.
 */
async function runComboBacktest() {
  const strategies = getComboSelectedStrategies();
  if (strategies.length < 2) {
    alert("Sélectionne au moins 2 stratégies pour le combo.");
    return;
  }

  const consensus = parseFloat(document.getElementById("combo-consensus").value) / 100;
  const resultsContainer = document.getElementById("combo-backtest-results");
  const signalContainer  = document.getElementById("combo-signal");

  resultsContainer.innerHTML = `<div class="loading"><div class="spinner"></div>Backtest du combo en cours…</div>`;
  if (signalContainer) signalContainer.innerHTML = "";

  try {
    const result = await api("/api/backtest/combo", {
      method: "POST",
      body: JSON.stringify({
        symbol:        State.symbol,
        timeframe:     State.timeframe,
        limit:         500,
        strategies:    strategies,
        weights:       {},
        consensus:     consensus,
        params_per_strategy: {},
        initial_capital: 1000,
        risk_per_trade:  2,
        stop_loss_pct:   3,
        take_profit_pct: 6,
      }),
    });

    renderComboResults(result, strategies, consensus, resultsContainer);
  } catch (e) {
    resultsContainer.innerHTML = `<div class="card"><p style="color:var(--red);">Erreur : ${e.message}</p></div>`;
  }
}

/**
 * Affiche les résultats du backtest combo.
 */
function renderComboResults(results, strategies, consensus, container) {
  const m = results.metrics || {};

  const returnColor = (m.total_return_pct || 0) >= 0 ? "var(--green)" : "var(--red)";

  const strategiesHtml = strategies.map(s => {
    const info = State.strategies[s];
    return `<span style="background:var(--bg-elevated); padding:3px 8px; border-radius:12px; font-size:11px;">${info ? info.name : s}</span>`;
  }).join(" + ");

  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        Résultats — Combo (${strategies.length} stratégies)
      </div>
      <div style="font-size:12px; color:var(--text-secondary); margin-bottom:12px; display:flex; flex-wrap:wrap; gap:4px;">
        ${strategiesHtml}
        &nbsp;|&nbsp; Consensus : ${Math.round(consensus * 100)}%
      </div>

      <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin-bottom:16px;">
        ${metricCard("Rendement total", formatPct(m.total_return_pct), returnColor)}
        ${metricCard("Nb. trades", m.total_trades || 0)}
        ${metricCard("Win Rate", formatPct(m.win_rate), m.win_rate >= 50 ? "var(--green)" : "var(--orange)")}
        ${metricCard("Sharpe Ratio", m.sharpe_ratio?.toFixed(2) || "—", m.sharpe_ratio >= 1 ? "var(--green)" : "var(--orange)")}
        ${metricCard("Drawdown max", formatPct(m.max_drawdown), "var(--red)")}
        ${metricCard("Profit Factor", m.profit_factor?.toFixed(2) || "—", m.profit_factor >= 1.5 ? "var(--green)" : "var(--orange)")}
      </div>

      <div style="font-size:12px; color:var(--text-secondary); padding:10px; background:var(--bg-elevated); border-radius:6px;">
        💡 <strong>Interprétation :</strong>
        Le combo a généré <strong>${m.total_trades || 0}</strong> signaux sur la période
        (vs les stratégies individuelles qui en génèrent plus mais avec plus de faux positifs).
        Un consensus de ${Math.round(consensus * 100)}% signifie que
        ${Math.round(consensus * strategies.length * 10) / 10} stratégies sur ${strategies.length} devaient être d'accord.
      </div>
    </div>`;
}

function formatPct(val) {
  if (val === undefined || val === null) return "—";
  return (val >= 0 ? "+" : "") + val.toFixed(1) + "%";
}

function metricCard(label, value, color = "var(--text-primary)") {
  return `
    <div style="text-align:center; padding:10px; background:var(--bg-elevated); border-radius:6px;">
      <div style="font-size:10px; color:var(--text-secondary); margin-bottom:4px;">${label}</div>
      <div style="font-size:16px; font-weight:700; color:${color};">${value}</div>
    </div>`;
}

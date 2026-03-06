/**
 * backtest.js — Page Backtester
 * Lance un backtest et affiche les résultats (courbe d'équité, métriques, trades).
 */

function initBacktestPage() {
  // Rien à charger au démarrage, on attend que l'utilisateur clique
}

/**
 * Applique un preset de période (timeframe + limit).
 * Prend en charge 1 mois → 3 ans.
 */
function applyPeriodPreset(val) {
  const presets = {
    "1m": ["1h",  720],   // 1 mois  ≈ 720 bougies 1h
    "3m": ["4h",  540],   // 3 mois  ≈ 540 bougies 4h
    "6m": ["4h", 1000],   // 6 mois  ≈ 1000 bougies 4h
    "1y": ["1d",  365],   // 1 an    ≈ 365 bougies 1j
    "2y": ["1d",  730],   // 2 ans   ≈ 730 bougies 1j
    "3y": ["1d", 1000],   // ~2.7 ans ≈ 1000 bougies 1j (max Binance)
  };
  const preset = presets[val];
  if (!preset) return;

  const tfSelect    = document.getElementById("bt-timeframe");
  const limitSelect = document.getElementById("bt-limit");

  if (tfSelect) {
    // S'assurer que l'option existe, sinon l'ajouter temporairement
    let found = false;
    for (const opt of tfSelect.options) {
      if (opt.value === preset[0]) { tfSelect.value = preset[0]; found = true; break; }
    }
    if (!found) {
      const opt = new Option(preset[0], preset[0], true, true);
      tfSelect.add(opt);
      tfSelect.value = preset[0];
    }
  }

  if (limitSelect) {
    // Même logique pour le select de limit
    let found = false;
    for (const opt of limitSelect.options) {
      if (parseInt(opt.value) === preset[1]) {
        limitSelect.value = opt.value; found = true; break;
      }
    }
    if (!found) {
      const label = _periodLabel(val, preset[0], preset[1]);
      const opt = new Option(label, preset[1], true, true);
      limitSelect.add(opt);
      limitSelect.value = preset[1];
    }
  }
}

function _periodLabel(val, tf, limit) {
  const names = { "1m":"1 mois", "3m":"3 mois", "6m":"6 mois", "1y":"1 an", "2y":"2 ans", "3y":"~2.7 ans" };
  return `${names[val] || val} (${tf} × ${limit})`;
}

async function runBacktest() {
  const btn = document.getElementById("btn-backtest");
  const resultsEl = document.getElementById("backtest-results");

  btn.disabled = true;
  btn.textContent = "⏳ Calcul en cours…";
  showLoading(resultsEl);

  const req = {
    symbol:          document.getElementById("bt-symbol").value,
    timeframe:       document.getElementById("bt-timeframe").value,
    limit:           parseInt(document.getElementById("bt-limit").value),
    strategy:        document.getElementById("bt-strategy").value,
    params:          State.strategyParams,
    initial_capital: parseFloat(document.getElementById("bt-capital").value),
    risk_per_trade:  parseFloat(document.getElementById("bt-risk").value),
    stop_loss_pct:   parseFloat(document.getElementById("bt-sl").value),
    take_profit_pct: parseFloat(document.getElementById("bt-tp").value),
  };

  try {
    const results = await api("/api/backtest", {
      method: "POST",
      body: JSON.stringify(req),
    });

    renderBacktestResults(results);
  } catch (e) {
    showError(resultsEl, e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "🚀 Lancer le Backtest";
  }
}

/**
 * Affiche tous les résultats du backtest.
 */
function renderBacktestResults(results) {
  const container = document.getElementById("backtest-results");
  const m = results.metrics;

  const totalReturnPositive = m.total_return >= 0;

  container.innerHTML = `
    <!-- Métriques clés -->
    <div class="card">
      <div class="card-title">📊 Résultats — ${results.strategy}</div>
      <div class="grid-4" style="margin-bottom:16px;">
        ${metricCard("Rendement total", m.total_return + "%",
            totalReturnPositive ? "positive" : "negative",
            m.explanations.total_return)}
        ${metricCard("Win Rate", m.win_rate + "%",
            m.win_rate >= 50 ? "positive" : m.win_rate >= 40 ? "neutral" : "negative",
            m.explanations.win_rate)}
        ${metricCard("Profit Factor", m.profit_factor,
            m.profit_factor >= 2 ? "positive" : m.profit_factor >= 1 ? "neutral" : "negative",
            m.explanations.profit_factor)}
        ${metricCard("Sharpe Ratio", m.sharpe_ratio,
            m.sharpe_ratio >= 1 ? "positive" : m.sharpe_ratio >= 0 ? "neutral" : "negative",
            m.explanations.sharpe_ratio)}
      </div>
      <div class="grid-4">
        ${metricCard("Drawdown Max", "-" + m.max_drawdown + "%",
            m.max_drawdown <= 10 ? "positive" : m.max_drawdown <= 20 ? "neutral" : "negative",
            m.explanations.max_drawdown)}
        ${metricCard("Nb. Trades", m.total_trades, "neutral", "Nombre total de trades exécutés.")}
        ${metricCard("Gain moyen", "+" + m.avg_win?.toFixed(2), "positive", "Gain moyen par trade gagnant.")}
        ${metricCard("Perte moyenne", m.avg_loss?.toFixed(2), "negative", "Perte moyenne par trade perdant.")}
      </div>
    </div>

    <!-- Capital initial vs final -->
    <div class="card">
      <div class="card-title">💰 Capital</div>
      <div style="display:flex; gap:32px; align-items:center;">
        <div>
          <div style="color:var(--text-secondary); font-size:12px;">Capital initial</div>
          <div style="font-size:24px; font-weight:700;">${results.initial_capital.toFixed(2)} €</div>
        </div>
        <div style="font-size:28px; color:var(--text-muted);">→</div>
        <div>
          <div style="color:var(--text-secondary); font-size:12px;">Capital final</div>
          <div style="font-size:24px; font-weight:700; color:${results.final_capital >= results.initial_capital ? "var(--green)" : "var(--red)"}">
            ${results.final_capital.toFixed(2)} €
          </div>
        </div>
        <div style="margin-left:16px; padding:12px 20px; background:${totalReturnPositive ? "rgba(63,185,80,.1)" : "rgba(248,81,73,.1)"}; border-radius:8px;">
          <span style="font-size:20px; font-weight:800; color:${totalReturnPositive ? "var(--green)" : "var(--red)"}">
            ${totalReturnPositive ? "+" : ""}${m.total_return}%
          </span>
        </div>
      </div>
    </div>

    <!-- Courbe d'équité -->
    <div class="card">
      <div class="card-title">📈 Courbe d'équité</div>
      <div id="equity-chart-container" style="height:300px;"></div>
    </div>

    <!-- Journal des trades -->
    <div class="card">
      <div class="card-title">📋 Journal des trades (${results.trades.length} trades)</div>
      ${renderTradesTable(results.trades)}
    </div>
  `;

  // Initialiser et remplir le graphique d'équité
  initEquityChart("equity-chart-container");
  updateEquityChart(results.equity_curve, results.initial_capital);

  // Aussi afficher les trades sur le graphique principal si disponible
  // (le graphique du lab doit être rechargé avec les trades)
}

function metricCard(label, value, colorClass, tooltip) {
  return `
    <div class="metric">
      <div class="metric-label">
        ${label}
        ${tooltip ? `<span class="tooltip" data-tip="${tooltip}">?</span>` : ""}
      </div>
      <div class="metric-value ${colorClass}">${value}</div>
    </div>`;
}

/**
 * Lance l'optimisation des paramètres pour la stratégie sélectionnée.
 */
async function runOptimizer() {
  const btn = document.getElementById("btn-optimize");
  const container = document.getElementById("optimizer-results");

  btn.disabled = true;
  btn.textContent = "⏳ Optimisation…";
  container.style.display = "block";
  container.innerHTML = `
    <div class="card">
      <div class="loading"><div class="spinner"></div>
        Grid search en cours — teste toutes les combinaisons de paramètres…<br>
        <span style="font-size:11px; color:var(--text-secondary); margin-top:4px; display:block;">
          Cela peut prendre 10 à 30 secondes selon le nombre de paramètres.
        </span>
      </div>
    </div>`;

  try {
    const result = await api("/api/optimize", {
      method: "POST",
      body: JSON.stringify({
        symbol:          document.getElementById("bt-symbol").value,
        timeframe:       document.getElementById("bt-timeframe").value,
        limit:           parseInt(document.getElementById("bt-limit").value),
        strategy:        document.getElementById("bt-strategy").value,
        initial_capital: parseFloat(document.getElementById("bt-capital").value),
        risk_per_trade:  parseFloat(document.getElementById("bt-risk").value),
        stop_loss_pct:   parseFloat(document.getElementById("bt-sl").value),
        take_profit_pct: parseFloat(document.getElementById("bt-tp").value),
      }),
    });

    renderOptimizerResults(result, container);
  } catch (e) {
    container.innerHTML = `<div class="card"><p style="color:var(--red);">Erreur optimiseur : ${e.message}</p></div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "🔍 Optimiser les paramètres";
  }
}

/**
 * Affiche les résultats du grid search.
 */
function renderOptimizerResults(data, container) {
  const results = data.results || [];
  if (!results.length) {
    container.innerHTML = `<div class="card"><p style="color:var(--text-secondary);">Aucune combinaison testée pour cette stratégie.</p></div>`;
    return;
  }

  const rows = results.map((r, i) => {
    const m = r.metrics || {};
    const params = Object.entries(r.params)
      .map(([k, v]) => `<span style="background:var(--bg-elevated); padding:2px 6px; border-radius:4px; font-size:10px; margin:1px;">${k}=${v}</span>`)
      .join(" ");
    const returnColor = (m.total_return || 0) >= 0 ? "var(--green)" : "var(--red)";
    return `
      <tr>
        <td style="font-weight:700; color:${i === 0 ? "var(--accent)" : "inherit"};">${i + 1}${i === 0 ? " 🏆" : ""}</td>
        <td style="font-size:11px;">${params}</td>
        <td style="color:${returnColor}; font-weight:600;">${(m.total_return || 0) >= 0 ? "+" : ""}${m.total_return?.toFixed(1)}%</td>
        <td>${m.win_rate?.toFixed(0)}%</td>
        <td style="color:${(m.sharpe_ratio || 0) >= 1 ? "var(--green)" : "var(--orange)"};">${m.sharpe_ratio?.toFixed(2)}</td>
        <td style="color:var(--red);">-${m.max_drawdown?.toFixed(1)}%</td>
        <td>${m.total_trades}</td>
        <td>
          <button class="btn btn-secondary" style="padding:3px 8px; font-size:11px;"
                  onclick='applyOptimizerParams(${JSON.stringify(r.params)})'>
            Utiliser
          </button>
        </td>
      </tr>`;
  }).join("");

  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        🔍 Paramètres optimaux — ${data.strategy}
        <span class="tooltip" data-tip="Le score composite = Sharpe×0.5 + rendement×0.3 − drawdown×0.2. Il récompense les stratégies régulières (bon Sharpe) plus que celles qui ont juste eu de la chance (gros rendement unique).">?</span>
      </div>
      <p style="font-size:12px; color:var(--text-secondary); margin-bottom:12px;">
        Top ${results.length} combinaisons trouvées. Clique sur "Utiliser" pour appliquer les paramètres aux sliders du Strategy Lab.
      </p>
      <div style="overflow-x:auto;">
        <table class="trades-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Paramètres</th>
              <th>Rendement <span class="tooltip" data-tip="Rendement total du backtest avec ces paramètres.">?</span></th>
              <th>Win Rate <span class="tooltip" data-tip="% de trades gagnants.">?</span></th>
              <th>Sharpe <span class="tooltip" data-tip="Ratio de Sharpe : rendement ajusté au risque. >1 = bon, >2 = excellent.">?</span></th>
              <th>Drawdown <span class="tooltip" data-tip="Perte maximale du pic au creux. Plus c'est bas, mieux c'est.">?</span></th>
              <th>Trades</th>
              <th></th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>`;
}

/**
 * Applique les paramètres optimaux aux sliders du Strategy Lab.
 */
function applyOptimizerParams(params) {
  Object.entries(params).forEach(([name, value]) => {
    State.strategyParams[name] = value;
    const slider = document.getElementById(`slider-${name}`);
    const valEl  = document.getElementById(`val-${name}`);
    if (slider) slider.value = value;
    if (valEl)  valEl.textContent = value;
  });

  // Scroll vers le Strategy Lab
  const labNav = document.querySelector('[data-page="lab"]');
  if (labNav) labNav.click();
}

function renderTradesTable(trades) {
  if (!trades?.length) return "<p style='color:var(--text-secondary)'>Aucun trade exécuté.</p>";

  return `
    <div style="overflow-x:auto; max-height:400px; overflow-y:auto;">
      <table class="trades-table">
        <thead>
          <tr>
            <th>#</th>
            <th>Entrée <span class="tooltip" data-tip="Date et heure d'ouverture du trade.">?</span></th>
            <th>Prix achat <span class="tooltip" data-tip="Prix auquel la position a été ouverte (achat).">?</span></th>
            <th>Prix vente <span class="tooltip" data-tip="Prix auquel la position a été fermée (vente).">?</span></th>
            <th>P&L <span class="tooltip" data-tip="Profit &amp; Loss : gain ou perte en euros sur ce trade.">?</span></th>
            <th>% <span class="tooltip" data-tip="Gain ou perte en % du capital engagé dans ce trade.">?</span></th>
            <th>Raison d'entrée <span class="tooltip" data-tip="Explication du signal qui a déclenché l'achat.">?</span></th>
            <th>Raison de sortie <span class="tooltip" data-tip="Stop-Loss = prix tombé trop bas. Take-Profit = objectif atteint. Signal = stratégie a dit de vendre.">?</span></th>
          </tr>
        </thead>
        <tbody>
          ${trades.map((t, i) => `
            <tr>
              <td>${i + 1}</td>
              <td>${formatDate(t.entry_time)}</td>
              <td>${formatPrice(t.entry_price)}</td>
              <td>${formatPrice(t.exit_price)}</td>
              <td class="${t.pnl >= 0 ? "pnl-positive" : "pnl-negative"}">
                ${t.pnl >= 0 ? "+" : ""}${t.pnl?.toFixed(2)}
              </td>
              <td class="${t.pnl_pct >= 0 ? "pnl-positive" : "pnl-negative"}">
                ${t.pnl_pct >= 0 ? "+" : ""}${t.pnl_pct?.toFixed(1)}%
              </td>
              <td style="max-width:200px; font-size:12px; color:var(--text-secondary);">
                ${t.signal_reason?.slice(0, 100) || "—"}…
              </td>
              <td style="max-width:200px; font-size:12px; color:var(--text-secondary);">
                ${t.exit_reason || "—"}
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>`;
}

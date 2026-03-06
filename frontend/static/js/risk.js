/**
 * risk.js — Gestionnaire de Risque
 * Calculateurs interactifs pour la gestion du risque.
 */

function initRiskPage() {
  // Charger les scénarios par défaut
  calculateScenarios();
}

/**
 * Calcule la taille de position optimale.
 */
async function calculatePositionSize() {
  const capital    = parseFloat(document.getElementById("risk-capital").value);
  const riskPct    = parseFloat(document.getElementById("risk-pct").value);
  const entryPrice = parseFloat(document.getElementById("risk-entry").value);
  const slPct      = parseFloat(document.getElementById("risk-sl-pct").value);
  const stopPrice  = entryPrice * (1 - slPct / 100);

  const resultEl = document.getElementById("position-size-result");

  try {
    const result = await api("/api/risk/position-size", {
      method: "POST",
      body: JSON.stringify({
        capital, risk_pct: riskPct,
        entry_price: entryPrice,
        stop_loss_price: stopPrice,
      }),
    });

    // Calculer aussi le take-profit (ratio 1:2 par défaut)
    const tpPct = slPct * 2;
    const tpPrice = entryPrice * (1 + tpPct / 100);
    const rr = await api("/api/risk/risk-reward", {
      method: "POST",
      body: JSON.stringify({
        entry_price: entryPrice,
        stop_loss_price: stopPrice,
        take_profit_price: tpPrice,
      }),
    });

    resultEl.innerHTML = `
      <div class="signal-box ${rr.is_good ? "buy" : "hold"}" style="margin-bottom:16px;">
        <div style="font-size:13px; color:var(--text-secondary);">${result.explanation}</div>
      </div>

      <div class="grid-3" style="margin-bottom:16px;">
        <div class="metric">
          <div class="metric-label">Quantité à acheter</div>
          <div class="metric-value neutral">${result.quantity}</div>
          <div class="metric-sub">unités</div>
        </div>
        <div class="metric">
          <div class="metric-label">Coût total</div>
          <div class="metric-value neutral">${result.total_cost} €</div>
          <div class="metric-sub">${result.cost_pct}% du capital</div>
        </div>
        <div class="metric">
          <div class="metric-label">Perte max</div>
          <div class="metric-value negative">-${result.risk_amount} €</div>
          <div class="metric-sub">${riskPct}% du capital</div>
        </div>
      </div>

      <div class="grid-3">
        <div class="metric">
          <div class="metric-label">Prix d'entrée</div>
          <div class="metric-value neutral">${formatPrice(entryPrice)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Stop-Loss (-${slPct}%)</div>
          <div class="metric-value negative">${formatPrice(stopPrice)}</div>
        </div>
        <div class="metric">
          <div class="metric-label">Take-Profit (+${tpPct.toFixed(1)}%)</div>
          <div class="metric-value positive">${formatPrice(tpPrice)}</div>
        </div>
      </div>

      <div style="margin-top:16px; padding:12px 16px; background:var(--bg-secondary); border-radius:6px;">
        <strong>Ratio Risque/Récompense : 1:${rr.ratio}</strong>
        ${rr.is_good ? " ✅ Excellent" : " ⚠️ Trop faible (vise 1:2 minimum)"}
        <br><span style="color:var(--text-secondary); font-size:12px;">${rr.explanation}</span>
      </div>
    `;
  } catch (e) {
    showError(resultEl, e.message);
  }
}

/**
 * Met à jour l'affichage du % de stop-loss sélectionné.
 */
function onSlPctChange(value) {
  document.getElementById("sl-pct-value").textContent = value + "%";
}

function onRiskPctChange(value) {
  document.getElementById("risk-pct-value").textContent = value + "%";
}

/**
 * Simule différents scénarios de performance.
 */
async function calculateScenarios() {
  const capital  = parseFloat(document.getElementById("scenario-capital")?.value || 1000);
  const riskPct  = parseFloat(document.getElementById("scenario-risk")?.value || 2);
  const nTrades  = parseInt(document.getElementById("scenario-trades")?.value || 20);

  const resultEl = document.getElementById("scenarios-result");
  if (!resultEl) return;

  try {
    const scenarios = await api("/api/risk/scenarios", {
      method: "POST",
      body: JSON.stringify({ capital, risk_pct: riskPct, n_trades: nTrades }),
    });

    resultEl.innerHTML = `
      <p style="color:var(--text-secondary); font-size:12px; margin-bottom:12px;">
        Simulation sur <strong>${nTrades} trades</strong> avec ${riskPct}% de risque par trade
        et un ratio récompense/risque de 1:2.
      </p>
      <table class="trades-table">
        <thead>
          <tr>
            <th>Win Rate</th>
            <th>Trades gagnés</th>
            <th>Trades perdus</th>
            <th>Capital final</th>
            <th>Rendement</th>
          </tr>
        </thead>
        <tbody>
          ${scenarios.map(s => `
            <tr>
              <td><strong>${s.win_rate}%</strong></td>
              <td class="pnl-positive">${s.wins} ✓</td>
              <td class="pnl-negative">${s.losses} ✗</td>
              <td style="font-weight:600;">${s.final_capital.toFixed(2)} €</td>
              <td class="${s.is_profitable ? "pnl-positive" : "pnl-negative"}">
                ${s.total_return >= 0 ? "+" : ""}${s.total_return.toFixed(1)}%
              </td>
            </tr>`).join("")}
        </tbody>
      </table>
      <p style="color:var(--text-secondary); font-size:11px; margin-top:8px;">
        💡 Avec un ratio 1:2, tu es rentable à partir de ~34% de win rate.
           La gestion du risque est plus importante que la précision !
      </p>
    `;
  } catch (e) {
    showError(resultEl, e.message);
  }
}

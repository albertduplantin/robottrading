/**
 * macro.js — Widget "Contexte Macro & Sentiment"
 *
 * Affiche les indicateurs contextuels externes :
 * Fear & Greed, Dominance BTC, VIX, DXY, Funding Rate
 * avec interprétations pédagogiques et signal global.
 */

/**
 * Charge et affiche les indicateurs macro.
 */
async function loadMacroContext() {
  const container = document.getElementById("macro-content");
  if (!container) return;

  container.innerHTML = `<div class="loading"><div class="spinner"></div>Récupération des données macro…</div>`;

  try {
    const data = await api(`/api/external?symbol=${encodeURIComponent(State.symbol)}`);
    renderMacroWidget(data, container);
  } catch (e) {
    container.innerHTML = `
      <div style="color:var(--text-secondary); font-size:13px; padding:8px;">
        Impossible de charger les données macro : ${e.message}.
        Vérifiez que <code>yfinance</code> est installé (<code>pip install yfinance</code>).
      </div>`;
  }
}

/**
 * Rend le widget macro avec les données reçues.
 */
function renderMacroWidget(data, container) {
  const signalColors = {
    bullish: "var(--green)",
    neutral: "var(--orange)",
    bearish: "var(--red)",
    error:   "var(--text-secondary)",
  };
  const signalEmoji = {
    bullish: "🟢",
    neutral: "🟡",
    bearish: "🔴",
    error:   "⚫",
  };
  const signalLabel = {
    bullish: "Haussier",
    neutral: "Neutre",
    bearish: "Baissier",
    error:   "N/A",
  };

  // Score global
  const globalColor = signalColors[data.global_signal] || "var(--text-secondary)";
  const globalEmoji = signalEmoji[data.global_signal] || "⚫";

  const globalHtml = `
    <div style="display:flex; align-items:center; gap:12px; padding:12px 0; border-bottom:1px solid var(--border); margin-bottom:16px;">
      <div style="font-size:28px;">${globalEmoji}</div>
      <div>
        <div style="font-weight:700; color:${globalColor}; font-size:15px;">
          Signal Global : ${signalLabel[data.global_signal] || data.global_signal}
        </div>
        <div style="font-size:12px; color:var(--text-secondary);">${data.global_message}</div>
      </div>
      <div style="margin-left:auto; font-size:11px; color:var(--text-muted);">
        Mis à jour : ${new Date(data.updated_at).toLocaleTimeString("fr-FR")}
      </div>
    </div>`;

  // Indicateurs individuels
  const indicatorsHtml = (data.indicators || []).map(ind => {
    const color = signalColors[ind.signal] || "var(--text-secondary)";
    const emoji = signalEmoji[ind.signal] || "⚫";
    const labelText = signalLabel[ind.signal] || ind.signal;

    // Barre de progression pour les indicateurs numériques
    let barHtml = "";
    if (ind.value !== null && typeof ind.value === "number") {
      // Pour Fear & Greed (0-100) et StochRSI-like
      const max = ind.name.includes("Fear") ? 100
                : ind.name.includes("VIX")  ? 50
                : ind.name.includes("DXY")  ? null
                : ind.name.includes("Dominance") ? 100
                : null;
      if (max) {
        const pct = Math.min(100, Math.max(0, (ind.value / max) * 100));
        barHtml = `
          <div style="background:var(--bg-elevated); border-radius:3px; height:6px; margin:6px 0;">
            <div style="background:${color}; width:${pct}%; height:100%; border-radius:3px; transition:width .5s;"></div>
          </div>`;
      }
    }

    return `
      <div style="padding:12px; background:var(--bg-elevated); border-radius:8px; border:1px solid var(--border);">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
          <span style="font-size:16px;">${emoji}</span>
          <span style="font-weight:600; font-size:13px;">${ind.name}</span>
          <span style="margin-left:auto; font-size:11px; background:${color}22; color:${color}; padding:2px 8px; border-radius:12px; font-weight:600;">
            ${labelText}
          </span>
        </div>
        <div style="font-size:13px; font-weight:700; color:var(--text-primary);">
          ${ind.label || (ind.value !== null ? ind.value : "N/A")}
        </div>
        ${barHtml}
        <div style="font-size:11px; color:var(--text-secondary); margin-top:4px; line-height:1.5;">
          ${ind.interpretation}
        </div>
        <div style="font-size:10px; color:var(--text-muted); margin-top:4px;">
          Source : ${ind.source}
        </div>
      </div>`;
  }).join("");

  container.innerHTML = globalHtml + `
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:12px;">
      ${indicatorsHtml}
    </div>`;
}

// Auto-chargement au démarrage du dashboard
document.addEventListener("DOMContentLoaded", () => {
  // Chargé seulement quand le dashboard est affiché
  // Le loadMacroContext() sera appelé par loadDashboard()
});

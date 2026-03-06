/**
 * paper.js — Page Paper Trading
 *
 * Permet de tester une stratégie en conditions réelles (sans argent)
 * sur plusieurs jours. Le serveur surveille automatiquement les signaux.
 *
 * Fonctionnalités :
 * - Pré-remplissage depuis la Watchlist (window._paperPrefill)
 * - Sélection multi-stratégies avec couleurs → combo automatique
 * - Graphique de décision (prix + signaux buy/sell) dans le détail
 */

// ─── Init ─────────────────────────────────────────────────────────────────────

async function initPaperPage() {
  const page = document.getElementById("page-paper");
  if (!page) return;

  page.innerHTML = `
    <div class="page-title">📋 Paper Trading</div>
    <div class="page-subtitle">
      Testez une stratégie en conditions réelles, sans risquer d'argent.
      Le serveur surveille automatiquement les signaux 24h/24.
      <span class="tooltip" data-tip="Le paper trading simule de vrais trades sans argent réel. Parfait pour valider une stratégie sur plusieurs semaines avant de risquer de l'argent.">?</span>
    </div>

    <div style="display:flex; gap:12px; margin-bottom:20px; flex-wrap:wrap;">
      <button class="btn btn-primary" onclick="showCreatePaperForm()">
        ➕ Nouvelle session
      </button>
      <button class="btn btn-secondary" onclick="initPaperPage()">
        🔄 Actualiser
      </button>
    </div>

    <div id="paper-create-area"></div>
    <div id="paper-sessions-list">
      <div class="loading"><div class="spinner"></div>Chargement…</div>
    </div>
    <div id="paper-session-detail"></div>
  `;

  await _loadPaperSessions();

  // Pré-remplissage depuis la Watchlist
  if (window._paperPrefill) {
    showCreatePaperForm(window._paperPrefill);
    window._paperPrefill = null;
  }
}

// ─── Liste des sessions ────────────────────────────────────────────────────────

async function _loadPaperSessions() {
  const container = document.getElementById("paper-sessions-list");
  if (!container) return;

  try {
    const sessions = await api("/api/paper/sessions");
    if (!sessions.length) {
      container.innerHTML = `
        <div class="card" style="text-align:center; color:var(--text-secondary); padding:32px;">
          Aucune session active.<br>
          <small>Crée une session pour commencer à surveiller une stratégie en live.</small>
        </div>`;
      return;
    }
    container.innerHTML = sessions.map(s => _renderSessionCard(s)).join("");
  } catch (e) {
    container.innerHTML = `<div class="card"><p style="color:var(--red);">Erreur : ${_esc(e.message)}</p></div>`;
  }
}

function _renderSessionCard(s) {
  const isActive    = s.status === "active";
  const signalBadge = _signalBadge(s.last_signal || "hold");
  const statusIcon  = isActive ? "🟢" : "⚫";
  const date        = new Date(s.created_at + "Z").toLocaleDateString("fr-FR", {
    day: "2-digit", month: "2-digit", year: "numeric",
  });

  return `
    <div class="paper-session-card ${isActive ? "active-session" : "stopped-session"}">
      <div style="flex:1; min-width:0;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
          <span>${statusIcon}</span>
          <strong style="font-size:14px;">${_esc(s.name)}</strong>
          ${signalBadge}
        </div>
        <div style="font-size:12px; color:var(--text-secondary); display:flex; gap:16px; flex-wrap:wrap;">
          <span>📈 ${_esc(s.symbol)}</span>
          <span>⏱ ${_esc(s.timeframe)}</span>
          <span>🧠 ${_esc(s.strategy_name)}</span>
          <span>💰 ${s.initial_capital}€</span>
          <span>📅 ${date}</span>
        </div>
      </div>
      <div style="display:flex; gap:8px; flex-shrink:0;">
        <button class="btn btn-secondary" style="font-size:12px;"
                onclick="openPaperDetail(${s.id})">
          Détails
        </button>
        ${isActive ? `
        <button class="btn btn-secondary" style="font-size:12px;"
                onclick="checkPaperNow(${s.id}, event)">
          ⚡ Vérifier
          <span class="tooltip" data-tip="Force une analyse immédiate sans attendre l'intervalle automatique (5min pour 1h, 15min pour 4h, 30min pour 1d).">?</span>
        </button>
        <button class="btn btn-secondary" style="font-size:12px; color:var(--red);"
                onclick="stopPaperSession(${s.id})">
          ⏹ Arrêter
        </button>` : `
        <button class="btn btn-secondary" style="font-size:12px; color:var(--red);"
                onclick="deletePaperSession(${s.id})"
                title="Supprimer définitivement cette session et tous ses trades">
          🗑️ Supprimer
        </button>`}
      </div>
    </div>`;
}

// ─── Détail d'une session ──────────────────────────────────────────────────────

async function openPaperDetail(sessionId) {
  const container = document.getElementById("paper-session-detail");
  if (!container) return;

  container.innerHTML = `<div class="loading"><div class="spinner"></div>Chargement du détail…</div>`;
  container.scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    const data = await api(`/api/paper/sessions/${sessionId}`);
    container.innerHTML = _renderSessionDetail(data);
    // Rendre les graphiques après le DOM
    setTimeout(() => _renderDecisionChart(sessionId), 50);
    setTimeout(() => _renderIndicatorChart(sessionId), 120);
  } catch (e) {
    container.innerHTML = `<div class="card"><p style="color:var(--red);">Erreur : ${_esc(e.message)}</p></div>`;
  }
}

function _renderSessionDetail(data) {
  const { session, current_signal, open_position, closed_trades, signals_history, stats } = data;

  // ── Signal actuel
  const signalHtml = current_signal ? `
    <div style="display:flex; align-items:center; gap:12px; margin-bottom:8px;">
      <span style="font-size:18px;">${_signalIcon(current_signal.action)}</span>
      <div>
        <div style="font-size:15px; font-weight:700;">${_signalLabel(current_signal.action)}</div>
        <div style="font-size:11px; color:var(--text-secondary);">
          @ ${current_signal.price?.toFixed(2) || "—"}€
          · ${_formatDate(current_signal.recorded_at)}
        </div>
      </div>
    </div>
    <div style="font-size:11px; color:var(--text-secondary); background:var(--bg-elevated);
                padding:8px; border-radius:6px; white-space:pre-wrap; max-height:80px; overflow:auto;">
      ${_esc(current_signal.reason || "—")}
    </div>` : `<div style="color:var(--text-secondary);">Aucun signal encore enregistré. Clique sur "⚡ Vérifier" pour forcer une analyse.</div>`;

  // ── Position ouverte
  const posHtml = open_position ? (() => {
    const pnl = open_position.live_pnl_pct;
    const pnlColor = pnl != null ? (pnl >= 0 ? "var(--green)" : "var(--red)") : "var(--text-primary)";
    const sl = (open_position.entry_price * (1 - session.stop_loss_pct)).toFixed(2);
    const tp = (open_position.entry_price * (1 + session.take_profit_pct)).toFixed(2);
    return `
      <div class="paper-position-box">
        <div style="font-weight:700; margin-bottom:8px;">📂 Position ouverte</div>
        <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:8px; font-size:12px;">
          <div><div style="color:var(--text-secondary);">Entrée</div>
               <div style="font-weight:600;">${open_position.entry_price?.toFixed(2)}€</div></div>
          <div><div style="color:var(--text-secondary);">Prix actuel</div>
               <div style="font-weight:600;">${open_position.current_price?.toFixed(2) || "—"}€</div></div>
          <div><div style="color:var(--text-secondary);">P&amp;L live</div>
               <div style="font-weight:700; color:${pnlColor};">
                 ${pnl != null ? (pnl >= 0 ? "+" : "") + pnl.toFixed(2) + "%" : "—"}
               </div></div>
          <div><div style="color:var(--red); font-size:11px;">Stop-loss</div>
               <div style="font-size:11px;">${sl}€</div></div>
          <div><div style="color:var(--green); font-size:11px;">Take-profit</div>
               <div style="font-size:11px;">${tp}€</div></div>
          <div><div style="color:var(--text-secondary); font-size:11px;">Quantité</div>
               <div style="font-size:11px;">${open_position.quantity?.toFixed(5)}</div></div>
        </div>
      </div>`;
  })() : "";

  // ── Statistiques
  const statsHtml = `
    <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:8px; margin-bottom:16px;">
      <div style="text-align:center; background:var(--bg-elevated); border-radius:6px; padding:10px;">
        <div style="font-size:10px; color:var(--text-secondary);">Trades fermés</div>
        <div style="font-size:18px; font-weight:700;">${stats.total_trades}</div>
      </div>
      <div style="text-align:center; background:var(--bg-elevated); border-radius:6px; padding:10px;">
        <div style="font-size:10px; color:var(--text-secondary);">Win Rate</div>
        <div style="font-size:18px; font-weight:700;
             color:${stats.win_rate >= 50 ? "var(--green)" : "var(--orange)"};">
          ${stats.win_rate}%
        </div>
      </div>
      <div style="text-align:center; background:var(--bg-elevated); border-radius:6px; padding:10px;">
        <div style="font-size:10px; color:var(--text-secondary);">P&amp;L total</div>
        <div style="font-size:18px; font-weight:700;
             color:${stats.total_pnl_pct >= 0 ? "var(--green)" : "var(--red)"};">
          ${stats.total_pnl_pct >= 0 ? "+" : ""}${stats.total_pnl_pct}%
        </div>
      </div>
    </div>`;

  // ── Trades fermés
  const tradesHtml = closed_trades.length ? `
    <div style="font-weight:600; margin-bottom:8px;">Trades fermés</div>
    <ul class="paper-timeline">
      ${closed_trades.map(t => {
        const pnlColor = t.pnl_pct >= 0 ? "var(--green)" : "var(--red)";
        const icon     = t.pnl_pct >= 0 ? "✅" : "❌";
        return `<li>
          <span class="pt-icon">${icon}</span>
          <span class="pt-price">${t.entry_price?.toFixed(2)}€ → ${t.exit_price?.toFixed(2)}€</span>
          <span class="pt-pnl" style="color:${pnlColor};">
            ${t.pnl_pct >= 0 ? "+" : ""}${t.pnl_pct?.toFixed(2)}%
          </span>
          <span style="font-size:11px; color:var(--text-secondary);">${_esc(t.exit_reason)}</span>
          <span class="pt-date">${_formatDate(t.exit_time, true)}</span>
        </li>`;
      }).join("")}
    </ul>` : `<div style="color:var(--text-secondary); font-size:12px;">Aucun trade fermé.</div>`;

  // ── Historique des signaux
  const signalsHtml = signals_history.length ? `
    <div style="font-weight:600; margin:16px 0 8px;">Signaux récents</div>
    <ul class="paper-timeline">
      ${signals_history.slice(0, 20).map(s => `<li>
        <span class="pt-icon">${_signalIcon(s.action)}</span>
        <span style="font-weight:600; font-size:12px;">${s.action.toUpperCase()}</span>
        <span class="pt-price">@ ${s.price?.toFixed(2)}€</span>
        <span class="pt-date">${_formatDate(s.recorded_at)}</span>
      </li>`).join("")}
    </ul>` : "";

  return `
    <div class="card" style="margin-top:16px;">
      <div class="card-title" style="display:flex; justify-content:space-between; align-items:center;">
        <span>📋 ${_esc(session.name)}</span>
        <button class="btn btn-secondary" style="font-size:11px;"
                onclick="document.getElementById('paper-session-detail').innerHTML=''">
          ✕ Fermer
        </button>
      </div>

      <div style="font-size:12px; color:var(--text-secondary); margin-bottom:16px; display:flex; gap:16px; flex-wrap:wrap;">
        <span>📈 ${_esc(session.symbol)}</span>
        <span>⏱ ${_esc(session.timeframe)}</span>
        <span>🧠 ${_esc(session.strategy_name)}</span>
        <span>💰 Capital : ${session.initial_capital}€</span>
        <span>🛑 SL : ${(session.stop_loss_pct * 100).toFixed(1)}%
          <span class="tooltip" data-tip="Stop-loss : si le prix baisse de ce % depuis l'entrée, la position est automatiquement fermée pour limiter les pertes.">?</span>
        </span>
        <span>🎯 TP : ${(session.take_profit_pct * 100).toFixed(1)}%
          <span class="tooltip" data-tip="Take-profit : si le prix monte de ce % depuis l'entrée, la position est fermée pour sécuriser les gains.">?</span>
        </span>
      </div>

      <div style="font-weight:600; margin-bottom:8px;">Signal actuel</div>
      ${signalHtml}

      ${posHtml}

      <!-- Graphique de décision -->
      <div style="font-weight:600; margin:12px 0 4px;">
        Graphique de décision
        <span class="tooltip" data-tip="Graphique des prix avec les signaux de la stratégie : flèche verte = achat, flèche rouge = vente. Permet de voir visuellement quand la stratégie entre et sort du marché.">?</span>
      </div>
      <div id="paper-decision-chart" class="paper-decision-chart-wrap"></div>

      <!-- Visualisation de l'indicateur -->
      <div style="margin-top:20px;">
        <div style="font-weight:600; margin-bottom:6px; display:flex; align-items:center; gap:6px;">
          📊 Comment la stratégie décide
          <span class="tooltip" data-tip="Visualisation de l'indicateur technique utilisé par la stratégie. Permet de comprendre comment les signaux d'achat et vente sont générés.">?</span>
        </div>
        <div id="paper-indicator-chart" class="paper-indicator-chart-wrap"></div>
        <div id="paper-indicator-desc" class="paper-indicator-desc"></div>
      </div>

      <div style="margin-top:20px;">${statsHtml}</div>
      ${tradesHtml}
      ${signalsHtml}
    </div>`;
}

// ─── Graphique de décision ─────────────────────────────────────────────────────

async function _renderDecisionChart(sessionId) {
  const container = document.getElementById("paper-decision-chart");
  if (!container || typeof LightweightCharts === "undefined") return;

  try {
    const data = await api(`/api/paper/sessions/${sessionId}/chart`);
    if (!data.candles || data.candles.length < 2) {
      container.innerHTML = `<div style="display:flex; align-items:center; justify-content:center; height:100%; color:var(--text-secondary); font-size:12px;">Pas encore de données (attends la première bougie fermée).</div>`;
      return;
    }

    const chart = LightweightCharts.createChart(container, {
      layout: {
        background: { color: "transparent" },
        textColor:  "#c9d1d9",
      },
      grid: {
        vertLines: { color: "rgba(255,255,255,.04)" },
        horzLines: { color: "rgba(255,255,255,.04)" },
      },
      crosshair: { mode: 1 },
      timeScale: { timeVisible: true, secondsVisible: false },
      rightPriceScale: { borderColor: "#30363d" },
      handleScroll: true,
      handleScale:  true,
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor:   "#2ecc71",
      downColor: "#e74c3c",
      borderUpColor:   "#2ecc71",
      borderDownColor: "#e74c3c",
      wickUpColor:   "#2ecc71",
      wickDownColor: "#e74c3c",
    });

    candleSeries.setData(data.candles);

    if (data.markers && data.markers.length > 0) {
      candleSeries.setMarkers(data.markers);
    }

    chart.timeScale().fitContent();

    // Redimensionner proprement
    const ro = new ResizeObserver(entries => {
      for (const entry of entries) {
        chart.resize(entry.contentRect.width, entry.contentRect.height);
      }
    });
    ro.observe(container);

  } catch (e) {
    container.innerHTML = `<div style="display:flex; align-items:center; justify-content:center; height:100%; color:var(--red); font-size:12px;">Erreur graphique : ${_esc(e.message)}</div>`;
  }
}

// ─── Formulaire de création (avec multi-stratégies) ───────────────────────────

async function showCreatePaperForm(prefill = {}) {
  const area = document.getElementById("paper-create-area");
  if (!area) return;

  const symbol   = prefill.symbol    || State.symbol || "BTC/USDT";
  const tf       = prefill.timeframe || "4h";

  // Charger le cache pour pré-colorer les stratégies
  let cacheData = null;
  try {
    const raw = await api(`/api/optimization/cache?symbol=${encodeURIComponent(symbol)}&timeframe=1d&mode=fast`);
    if (raw && Object.keys(raw).length > 0) cacheData = raw;
  } catch {}

  const strategies = State.strategies || {};
  const stratList  = Object.entries(strategies).filter(([k]) => k !== "combo");

  // Trier par score si cache disponible
  const sorted = stratList.map(([key, info]) => ({
    key,
    name:  info.name,
    score: cacheData?.[key]?.score ?? null,
    metrics: cacheData?.[key]?.metrics ?? null,
    params:  cacheData?.[key]?.params ?? {},
  })).sort((a, b) => {
    if (a.score === null && b.score === null) return 0;
    if (a.score === null) return 1;
    if (b.score === null) return -1;
    return b.score - a.score;
  });

  const stratCheckboxes = sorted.map(d => {
    const isPreselected = prefill.stratName === d.key;
    const perfClass     = d.score !== null
      ? (d.score > 0.5 ? "perf-green" : d.score > 0 ? "perf-orange" : "perf-red")
      : "";
    const badge = d.score !== null
      ? `<span style="font-size:10px; color:${d.score > 0.5 ? "var(--green)" : d.score > 0 ? "var(--orange)" : "var(--red)"};">
           ${d.score > 0.5 ? "★★★" : d.score > 0 ? "★★☆" : "★☆☆"}
         </span>`
      : "";
    const metrics = d.metrics
      ? `<span style="font-size:10px; color:var(--text-secondary); margin-left:auto;">
           ${d.metrics.total_return >= 0 ? "+" : ""}${d.metrics.total_return?.toFixed(1)}%
           &nbsp;|&nbsp;${d.metrics.win_rate?.toFixed(0)}% WR
         </span>`
      : "";

    return `
      <label class="strat-check-item ${perfClass} ${isPreselected ? "selected" : ""}"
             onclick="toggleStratCheck(this)">
        <input type="checkbox" value="${d.key}" ${isPreselected ? "checked" : ""}
               style="width:14px; height:14px;" onchange="updateComboFooter()">
        <div style="flex:1; display:flex; align-items:center; gap:6px;">
          <span style="font-weight:600; font-size:12px;">${_esc(d.name)}</span>
          ${badge}
        </div>
        ${metrics}
      </label>`;
  }).join("");

  area.innerHTML = `
    <div class="card" style="margin-bottom:16px;">
      <div class="card-title">➕ Nouvelle session paper trading</div>
      <p style="font-size:12px; color:var(--text-secondary); margin-bottom:16px;">
        Le serveur vérifiera automatiquement les nouveaux signaux en arrière-plan,
        même si tu fermes cet onglet (tant que debug.bat reste ouvert).
      </p>

      <div class="paper-create-form">
        <div>
          <label>Nom de la session</label>
          <input type="text" id="pt-name" value="Session test" class="input">
        </div>
        <div>
          <label>Symbole</label>
          <input type="text" id="pt-symbol" value="${_esc(symbol)}" class="input">
        </div>
        <div>
          <label>Timeframe</label>
          <select id="pt-timeframe" class="input">
            <option value="1h" ${tf === "1h" ? "selected" : ""}>1h (vérif. toutes 5min)</option>
            <option value="4h" ${tf === "4h" ? "selected" : ""}>4h (vérif. toutes 15min)</option>
            <option value="1d" ${tf === "1d" ? "selected" : ""}>1d (vérif. toutes 30min)</option>
          </select>
        </div>
        <div>
          <label>Capital initial (€)</label>
          <input type="number" id="pt-capital" value="1000" min="100" class="input">
        </div>
        <div>
          <label>
            Stop-loss (%)
            <span class="tooltip" data-tip="Si le prix baisse de ce pourcentage depuis votre entrée, la position est fermée automatiquement pour limiter les pertes.">?</span>
          </label>
          <input type="number" id="pt-sl" value="3" min="0.5" max="20" step="0.5" class="input">
        </div>
        <div>
          <label>
            Take-profit (%)
            <span class="tooltip" data-tip="Si le prix monte de ce pourcentage depuis votre entrée, la position est fermée pour sécuriser les gains.">?</span>
          </label>
          <input type="number" id="pt-tp" value="6" min="1" max="50" step="0.5" class="input">
        </div>
      </div>

      <div style="margin-bottom:8px; display:flex; align-items:center; gap:8px;">
        <strong style="font-size:13px;">Stratégies</strong>
        <span class="tooltip" data-tip="Coche 1 stratégie pour du trading simple. Coche 2 ou plus pour créer automatiquement un combo : les stratégies votent ensemble, ce qui réduit les faux signaux.">?</span>
        ${cacheData ? `<span style="font-size:11px; color:var(--green);">★ = performance sur ${_esc(symbol)}</span>` : ""}
      </div>
      <div id="pt-strategies" style="max-height:320px; overflow-y:auto;">
        ${stratCheckboxes}
      </div>

      <div id="pt-combo-footer" style="margin:10px 0; font-size:12px; color:var(--text-secondary);"></div>

      <div style="display:flex; gap:8px; margin-top:12px;">
        <button class="btn btn-primary" onclick="startPaperSession()">
          🚀 Démarrer la surveillance
        </button>
        <button class="btn btn-secondary" onclick="document.getElementById('paper-create-area').innerHTML=''">
          Annuler
        </button>
      </div>
    </div>`;

  updateComboFooter();
}

function toggleStratCheck(label) {
  const cb = label.querySelector("input[type=checkbox]");
  if (!cb) return;
  // Le clic natif sur le label gère déjà cb.checked — on sync juste le style
  setTimeout(() => {
    label.classList.toggle("selected", cb.checked);
    updateComboFooter();
  }, 0);
}

function updateComboFooter() {
  const footer   = document.getElementById("pt-combo-footer");
  if (!footer) return;
  const selected = _getCheckedStrategies();
  if (selected.length === 0) {
    footer.textContent = "⚠️ Sélectionne au moins 1 stratégie.";
    footer.style.color = "var(--orange)";
  } else if (selected.length === 1) {
    footer.textContent = `✓ 1 stratégie sélectionnée`;
    footer.style.color = "var(--green)";
  } else {
    footer.innerHTML = `
      <strong>🔀 Combo de ${selected.length} stratégies</strong> — consensus 50%
      <span class="tooltip" data-tip="En mode combo, les stratégies votent ensemble. 'Consensus 50%' = la majorité doit dire BUY pour déclencher un achat. Réduit les faux signaux.">?</span>`;
    footer.style.color = "var(--accent)";
  }
}

function _getCheckedStrategies() {
  return Array.from(
    document.querySelectorAll("#pt-strategies input[type=checkbox]:checked")
  ).map(cb => cb.value);
}

async function startPaperSession() {
  const name     = document.getElementById("pt-name")?.value.trim()  || "Session";
  const symbol   = document.getElementById("pt-symbol")?.value.trim()|| "BTC/USDT";
  const tf       = document.getElementById("pt-timeframe")?.value     || "4h";
  const capital  = parseFloat(document.getElementById("pt-capital")?.value) || 1000;
  const sl       = parseFloat(document.getElementById("pt-sl")?.value)  / 100 || 0.03;
  const tp       = parseFloat(document.getElementById("pt-tp")?.value)  / 100 || 0.06;

  const selected = _getCheckedStrategies();
  if (selected.length === 0) {
    alert("Sélectionne au moins 1 stratégie.");
    return;
  }

  const stratName = selected.length === 1 ? selected[0] : "combo";
  const params    = selected.length === 1
    ? {}
    : { strategies: selected, consensus: 0.5, weights: {} };

  try {
    await api("/api/paper/sessions", {
      method: "POST",
      body: JSON.stringify({
        name, symbol, timeframe: tf,
        strategy_name: stratName, strategy_params: params,
        initial_capital: capital, stop_loss_pct: sl, take_profit_pct: tp,
      }),
    });
    document.getElementById("paper-create-area").innerHTML = "";
    await _loadPaperSessions();
  } catch (e) {
    alert("Erreur : " + e.message);
  }
}

// ─── Actions ──────────────────────────────────────────────────────────────────

async function stopPaperSession(sessionId) {
  if (!confirm("Arrêter cette session paper trading ?")) return;
  try {
    await api(`/api/paper/sessions/${sessionId}`, { method: "DELETE" });
    await _loadPaperSessions();
    document.getElementById("paper-session-detail").innerHTML = "";
  } catch (e) {
    alert("Erreur : " + e.message);
  }
}

async function deletePaperSession(sessionId) {
  if (!confirm("Supprimer définitivement cette session et tous ses trades ? Cette action est irréversible.")) return;
  try {
    await api(`/api/paper/sessions/${sessionId}/purge`, { method: "DELETE" });
    await _loadPaperSessions();
    document.getElementById("paper-session-detail").innerHTML = "";
  } catch (e) {
    alert("Erreur : " + e.message);
  }
}

async function checkPaperNow(sessionId, evt) {
  const btn = evt?.target?.closest("button");
  if (btn) { btn.disabled = true; btn.textContent = "⏳…"; }
  try {
    await api(`/api/paper/sessions/${sessionId}/check`, { method: "POST" });
    await _loadPaperSessions();
    const detail = document.getElementById("paper-session-detail");
    if (detail && detail.innerHTML) await openPaperDetail(sessionId);
  } catch (e) {
    alert("Erreur : " + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "⚡ Vérifier"; }
  }
}

// ─── Graphique de l'indicateur technique ─────────────────────────────────────

async function _renderIndicatorChart(sessionId) {
  const container = document.getElementById("paper-indicator-chart");
  const descEl    = document.getElementById("paper-indicator-desc");
  if (!container || typeof LightweightCharts === "undefined") return;

  container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-secondary);font-size:12px;"><div class="spinner" style="width:16px;height:16px;"></div></div>`;

  try {
    const data = await api(`/api/paper/sessions/${sessionId}/indicators`);

    if (descEl && data.description) {
      descEl.innerHTML = `<div class="paper-indicator-desc"><strong>${_esc(data.display_name)}</strong> — <span style="line-height:1.6;">${data.description}</span></div>`;
    }

    if (!data.chart_type || !data.candles?.length) {
      container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-secondary);font-size:12px;">Mode combo : visualisation non disponible.</div>`;
      return;
    }

    container.innerHTML = "";
    if (data.chart_type === "overlay") {
      _renderOverlayChart(container, data);
    } else {
      _renderOscillatorChart(container, data);
    }
  } catch (e) {
    container.innerHTML = `<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--red);font-size:12px;">Erreur : ${_esc(e.message)}</div>`;
  }
}

/** Crée un LightweightCharts standard avec le thème sombre du projet. */
function _makePaperChart(el) {
  return LightweightCharts.createChart(el, {
    layout: { background: { color: "transparent" }, textColor: "#c9d1d9", fontSize: 11 },
    grid:   { vertLines: { color: "rgba(255,255,255,.04)" }, horzLines: { color: "rgba(255,255,255,.04)" } },
    crosshair: { mode: 1 },
    timeScale: { timeVisible: true, secondsVisible: false, borderColor: "#30363d" },
    rightPriceScale: { borderColor: "#30363d" },
    handleScroll: true,
    handleScale:  true,
  });
}

/** Convertit les valeurs d'un indicateur en tableau {time, value} pour LightweightCharts. */
function _toLineData(candles, values) {
  const out = [];
  for (let i = 0; i < candles.length && i < values.length; i++) {
    if (values[i] !== null && values[i] !== undefined) {
      out.push({ time: candles[i].time, value: values[i] });
    }
  }
  return out;
}

/** S'abonne au ResizeObserver pour redimensionner un chart automatiquement. */
function _observeChartResize(chart, el) {
  const ro = new ResizeObserver(entries => {
    for (const e of entries) chart.resize(e.contentRect.width, e.contentRect.height);
  });
  ro.observe(el);
}

/**
 * Graphique overlay : bougies de prix + indicateurs superposés
 * (MA Crossover, Bollinger, Supertrend, Ichimoku, LinReg Channel)
 */
function _renderOverlayChart(container, data) {
  const { candles, indicators, strategy_name } = data;
  const chart = _makePaperChart(container);

  const cSeries = chart.addCandlestickSeries({
    upColor: "#2ecc71", downColor: "#e74c3c",
    borderUpColor: "#2ecc71", borderDownColor: "#e74c3c",
    wickUpColor: "#2ecc71", wickDownColor: "#e74c3c",
  });
  cSeries.setData(candles);

  if (strategy_name === "ma_crossover") {
    const fast = chart.addLineSeries({ color: "#58a6ff", lineWidth: 2, title: indicators.fast_label });
    const slow = chart.addLineSeries({ color: "#e3b341", lineWidth: 2, title: indicators.slow_label });
    fast.setData(_toLineData(candles, indicators.fast));
    slow.setData(_toLineData(candles, indicators.slow));

  } else if (strategy_name === "bollinger") {
    const upper  = chart.addLineSeries({ color: "#e74c3c", lineWidth: 1, title: "BB Sup." });
    const middle = chart.addLineSeries({ color: "rgba(201,209,217,0.5)", lineWidth: 1, title: "SMA", lineStyle: 2 });
    const lower  = chart.addLineSeries({ color: "#2ecc71", lineWidth: 1, title: "BB Inf." });
    upper.setData(_toLineData(candles, indicators.upper));
    middle.setData(_toLineData(candles, indicators.middle));
    lower.setData(_toLineData(candles, indicators.lower));

  } else if (strategy_name === "supertrend") {
    const stVals  = indicators.supertrend;
    const dirVals = indicators.direction;
    const bullData = [], bearData = [];
    for (let i = 0; i < candles.length; i++) {
      if (stVals[i] !== null) {
        if (dirVals[i] === 1)  bullData.push({ time: candles[i].time, value: stVals[i] });
        if (dirVals[i] === -1) bearData.push({ time: candles[i].time, value: stVals[i] });
      }
    }
    chart.addLineSeries({ color: "#2ecc71", lineWidth: 2, title: "Haussier" }).setData(bullData);
    chart.addLineSeries({ color: "#e74c3c", lineWidth: 2, title: "Baissier" }).setData(bearData);

  } else if (strategy_name === "ichimoku") {
    chart.addLineSeries({ color: "#e74c3c", lineWidth: 1, title: "Tenkan" }).setData(_toLineData(candles, indicators.tenkan));
    chart.addLineSeries({ color: "#58a6ff", lineWidth: 1, title: "Kijun"  }).setData(_toLineData(candles, indicators.kijun));
    chart.addLineSeries({ color: "#2ecc71", lineWidth: 1, title: "Senkou A", lineStyle: 2 }).setData(_toLineData(candles, indicators.senkou_a));
    chart.addLineSeries({ color: "#e3b341", lineWidth: 1, title: "Senkou B", lineStyle: 2 }).setData(_toLineData(candles, indicators.senkou_b));

  } else if (strategy_name === "linear_regression_channel") {
    chart.addLineSeries({ color: "rgba(201,209,217,0.8)", lineWidth: 1, title: "Médiane" }).setData(_toLineData(candles, indicators.midline));
    chart.addLineSeries({ color: "#e74c3c", lineWidth: 1, title: "Bande sup.", lineStyle: 2 }).setData(_toLineData(candles, indicators.upper));
    chart.addLineSeries({ color: "#2ecc71", lineWidth: 1, title: "Bande inf.", lineStyle: 2 }).setData(_toLineData(candles, indicators.lower));
  }

  chart.timeScale().fitContent();
  _observeChartResize(chart, container);
}

/**
 * Graphique oscillateur : panneau indicateur seul (sans bougies de prix)
 * (RSI, MACD, StochRSI, ADX, VWAP Z-Score)
 */
function _renderOscillatorChart(container, data) {
  const { candles, indicators, strategy_name } = data;
  const chart = _makePaperChart(container);

  if (strategy_name === "rsi") {
    const s = chart.addLineSeries({ color: "#58a6ff", lineWidth: 2, title: "RSI" });
    s.setData(_toLineData(candles, indicators.rsi));
    s.createPriceLine({ price: indicators.overbought, color: "#e74c3c", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `${indicators.overbought}` });
    s.createPriceLine({ price: indicators.oversold,   color: "#2ecc71", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `${indicators.oversold}` });
    s.createPriceLine({ price: 50, color: "rgba(201,209,217,0.2)", lineWidth: 1, lineStyle: 0, axisLabelVisible: false });

  } else if (strategy_name === "macd") {
    const macdLine   = chart.addLineSeries({ color: "#58a6ff", lineWidth: 2, title: "MACD" });
    const signalLine = chart.addLineSeries({ color: "#e3b341", lineWidth: 1, title: "Signal" });
    const hist       = chart.addHistogramSeries({ title: "Histogramme" });
    macdLine.setData(_toLineData(candles, indicators.macd));
    signalLine.setData(_toLineData(candles, indicators.signal));
    hist.setData(
      candles.map((c, i) => {
        const v = indicators.histogram[i];
        if (v === null || v === undefined) return null;
        return { time: c.time, value: v, color: v >= 0 ? "rgba(46,204,113,0.7)" : "rgba(231,76,60,0.7)" };
      }).filter(Boolean)
    );
    macdLine.createPriceLine({ price: 0, color: "rgba(201,209,217,0.2)", lineWidth: 1, lineStyle: 0, axisLabelVisible: false });

  } else if (strategy_name === "stoch_rsi") {
    const kLine = chart.addLineSeries({ color: "#58a6ff", lineWidth: 2, title: "%K" });
    const dLine = chart.addLineSeries({ color: "#e3b341", lineWidth: 1, title: "%D" });
    kLine.setData(_toLineData(candles, indicators.k));
    dLine.setData(_toLineData(candles, indicators.d));
    kLine.createPriceLine({ price: indicators.overbought, color: "#e74c3c", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `${indicators.overbought}` });
    kLine.createPriceLine({ price: indicators.oversold,   color: "#2ecc71", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `${indicators.oversold}` });

  } else if (strategy_name === "adx") {
    const adxLine  = chart.addLineSeries({ color: "#e3b341", lineWidth: 2, title: "ADX" });
    const diPlus   = chart.addLineSeries({ color: "#2ecc71", lineWidth: 1, title: "DI+" });
    const diMinus  = chart.addLineSeries({ color: "#e74c3c", lineWidth: 1, title: "DI−" });
    adxLine.setData(_toLineData(candles, indicators.adx));
    diPlus.setData(_toLineData(candles, indicators.di_plus));
    diMinus.setData(_toLineData(candles, indicators.di_minus));
    adxLine.createPriceLine({
      price: indicators.adx_threshold, color: "rgba(201,209,217,0.4)",
      lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `Seuil ${indicators.adx_threshold}`,
    });

  } else if (strategy_name === "vwap_zscore") {
    const zLine = chart.addLineSeries({ color: "#58a6ff", lineWidth: 2, title: "Z-Score" });
    zLine.setData(_toLineData(candles, indicators.zscore));
    zLine.createPriceLine({ price:  indicators.z_threshold, color: "#e74c3c", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `+${indicators.z_threshold}` });
    zLine.createPriceLine({ price: -indicators.z_threshold, color: "#2ecc71", lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: `-${indicators.z_threshold}` });
    zLine.createPriceLine({ price: 0, color: "rgba(201,209,217,0.2)", lineWidth: 1, lineStyle: 0, axisLabelVisible: false });
  }

  chart.timeScale().fitContent();
  _observeChartResize(chart, container);
}

// ─── Helpers d'affichage ──────────────────────────────────────────────────────

function _signalBadge(action) {
  const map = {
    buy:  ["paper-signal-badge paper-signal-buy",  "📈 BUY"],
    sell: ["paper-signal-badge paper-signal-sell", "📉 SELL"],
    hold: ["paper-signal-badge paper-signal-hold", "⏸ HOLD"],
  };
  const [cls, label] = map[action] || map.hold;
  return `<span class="${cls}">${label}</span>`;
}

function _signalIcon(action) {
  return { buy: "📈", sell: "📉", hold: "⏸️" }[action] || "⏸️";
}

function _signalLabel(action) {
  return { buy: "Signal ACHETER", sell: "Signal VENDRE", hold: "Signal ATTENDRE" }[action] || "—";
}

function _formatDate(val, isTimestamp = false) {
  if (!val) return "—";
  const d = isTimestamp
    ? new Date(val * 1000)
    : new Date(val + (String(val).includes("T") ? "Z" : ""));
  return d.toLocaleString("fr-FR", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });
}

function _esc(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

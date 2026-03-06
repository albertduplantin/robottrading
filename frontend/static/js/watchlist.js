/**
 * watchlist.js — Page principale Watchlist
 *
 * - Ajouter des cryptos à surveiller
 * - Analyser les 10 stratégies (mode rapide ou approfondi)
 * - Éditer les paramètres de chaque stratégie et les sauvegarder
 * - Lancer le paper trading en un clic (modal avec SL/TP)
 */

// ─── Constantes ───────────────────────────────────────────────────────────────

// 25 cryptos triées par capitalisation boursière (stablecoins exclus)
const POPULAR_SYMBOLS = [
  { symbol: "BTC/USDT",  icon: "₿",  name: "Bitcoin" },
  { symbol: "ETH/USDT",  icon: "Ξ",  name: "Ethereum" },
  { symbol: "BNB/USDT",  icon: "🔸", name: "BNB" },
  { symbol: "SOL/USDT",  icon: "◎",  name: "Solana" },
  { symbol: "XRP/USDT",  icon: "✕",  name: "XRP" },
  { symbol: "ADA/USDT",  icon: "₳",  name: "Cardano" },
  { symbol: "DOGE/USDT", icon: "Ð",  name: "Dogecoin" },
  { symbol: "TON/USDT",  icon: "💎", name: "Toncoin" },
  { symbol: "AVAX/USDT", icon: "🔺", name: "Avalanche" },
  { symbol: "SHIB/USDT", icon: "🐕", name: "Shiba Inu" },
  { symbol: "LINK/USDT", icon: "🔗", name: "Chainlink" },
  { symbol: "TRX/USDT",  icon: "♦",  name: "TRON" },
  { symbol: "DOT/USDT",  icon: "●",  name: "Polkadot" },
  { symbol: "MATIC/USDT",icon: "🔷", name: "Polygon" },
  { symbol: "LTC/USDT",  icon: "Ł",  name: "Litecoin" },
  { symbol: "NEAR/USDT", icon: "Ⓝ",  name: "NEAR Protocol" },
  { symbol: "UNI/USDT",  icon: "🦄", name: "Uniswap" },
  { symbol: "ATOM/USDT", icon: "⚛",  name: "Cosmos" },
  { symbol: "APT/USDT",  icon: "🅐",  name: "Aptos" },
  { symbol: "ICP/USDT",  icon: "∞",  name: "Internet Computer" },
  { symbol: "XLM/USDT",  icon: "✦",  name: "Stellar" },
  { symbol: "ARB/USDT",  icon: "🔵", name: "Arbitrum" },
  { symbol: "OP/USDT",   icon: "🔴", name: "Optimism" },
  { symbol: "SUI/USDT",  icon: "💧", name: "Sui" },
  { symbol: "FIL/USDT",  icon: "📁", name: "Filecoin" },
];

// Symboles actuellement dans la watchlist (mis à jour par _loadWatchlist)
let _wlSymbols = [];

// Définitions des paramètres éditables par stratégie
// type "int" → slider entier  |  type "select" → options fixes
const STRATEGY_PARAM_DEFS = {
  rsi: [
    { key: "rsi_period", label: "Période RSI",   min: 5,  max: 30,  step: 1, type: "int" },
    { key: "oversold",   label: "Seuil survente", min: 10, max: 40, step: 1, type: "int" },
    { key: "overbought", label: "Seuil surachat", min: 60, max: 90, step: 1, type: "int" },
  ],
  ma_crossover: [
    { key: "fast_period", label: "MA rapide",  min: 3,  max: 30,  step: 1, type: "int" },
    { key: "slow_period", label: "MA lente",   min: 10, max: 100, step: 1, type: "int" },
    { key: "ma_type",     label: "Type de MA", type: "select", options: ["EMA", "SMA"] },
  ],
  macd: [
    { key: "fast_period",   label: "Période rapide", min: 3,  max: 20, step: 1, type: "int" },
    { key: "slow_period",   label: "Période lente",  min: 10, max: 40, step: 1, type: "int" },
    { key: "signal_period", label: "Signal",         min: 3,  max: 15, step: 1, type: "int" },
  ],
  bollinger: [
    { key: "bb_period", label: "Période",              min: 10, max: 30, step: 1, type: "int" },
    { key: "bb_std",    label: "Écart-type (÷10=σ)",   min: 10, max: 30, step: 1, type: "int" },
  ],
  stoch_rsi: [
    { key: "rsi_period",   label: "Période RSI",    min: 5,  max: 21, step: 1, type: "int" },
    { key: "stoch_period", label: "Période Stoch",  min: 5,  max: 21, step: 1, type: "int" },
    { key: "smooth_k",     label: "Lissage K",      min: 1,  max: 5,  step: 1, type: "int" },
    { key: "smooth_d",     label: "Lissage D",      min: 1,  max: 5,  step: 1, type: "int" },
    { key: "oversold",     label: "Seuil survente",  min: 5,  max: 35, step: 1, type: "int" },
    { key: "overbought",   label: "Seuil surachat",  min: 65, max: 95, step: 1, type: "int" },
  ],
  supertrend: [
    { key: "atr_period",  label: "Période ATR",             min: 5,  max: 20, step: 1, type: "int" },
    { key: "multiplier",  label: "Multiplicateur (÷10=×)",  min: 10, max: 50, step: 1, type: "int" },
  ],
  adx: [
    { key: "adx_period",    label: "Période ADX",   min: 7,  max: 28, step: 1, type: "int" },
    { key: "adx_threshold", label: "Seuil ADX",     min: 15, max: 40, step: 1, type: "int" },
    { key: "di_threshold",  label: "Seuil DI",      min: 0,  max: 15, step: 1, type: "int" },
  ],
  ichimoku: [
    { key: "tenkan_period",   label: "Tenkan",    min: 5,  max: 15, step: 1, type: "int" },
    { key: "kijun_period",    label: "Kijun",     min: 15, max: 40, step: 1, type: "int" },
    { key: "senkou_b_period", label: "Senkou B",  min: 30, max: 80, step: 1, type: "int" },
    { key: "require_cloud",   label: "Filtre nuage", type: "select",
      options: [{v: 1, l: "Oui (plus sûr)"}, {v: 0, l: "Non (plus de trades)"}] },
  ],
  vwap_zscore: [
    { key: "period",      label: "Période",              min: 10, max: 50, step: 1, type: "int" },
    { key: "z_threshold", label: "Seuil Z (÷10=seuil)", min: 10, max: 30, step: 1, type: "int" },
  ],
  linreg: [
    { key: "period",  label: "Période",               min: 15, max: 100, step: 5, type: "int" },
    { key: "num_std", label: "Écarts-type (÷10=σ)",   min: 10, max: 30,  step: 1, type: "int" },
    { key: "min_r2",  label: "R² minimum (÷100=seuil)",min: 0, max: 90,  step: 5, type: "int" },
  ],
};

// ─── Init ─────────────────────────────────────────────────────────────────────

async function initWatchlistPage() {
  const page = document.getElementById("page-watchlist");
  if (!page) return;

  page.innerHTML = `
    <div class="page-title">🏠 Watchlist</div>
    <div class="page-subtitle">
      Suis tes cryptos préférées, analyse automatiquement les meilleures stratégies
      et lance le paper trading en un clic.
    </div>

    <div style="display:flex; gap:10px; margin-bottom:8px; flex-wrap:wrap; align-items:center;">
      <div style="position:relative;">
        <button class="btn btn-primary" onclick="showAddCryptoPopup(this)">
          ＋ Ajouter une crypto
        </button>
      </div>
      <button class="btn btn-secondary" onclick="initWatchlistPage()">🔄 Actualiser</button>
      <span class="tooltip" data-tip="Ajoute des cryptos à ta liste. Pour chaque crypto, lance 'Rapide' (~15s) pour un premier aperçu, ou 'Approfondi' (~2min) pour une analyse complète sur plus de combinaisons de paramètres.">?</span>
    </div>

    <div id="wl-list">
      <div class="loading"><div class="spinner"></div>Chargement…</div>
    </div>`;

  await _loadWatchlist();
}

async function _loadWatchlist() {
  const container = document.getElementById("wl-list");
  if (!container) return;

  try {
    const items = await api("/api/watchlist");
    _wlSymbols = items.map(it => it.symbol);

    if (!items.length) {
      container.innerHTML = `
        <div class="card" style="text-align:center; color:var(--text-secondary); padding:40px 20px;">
          <div style="font-size:48px; margin-bottom:12px;">📭</div>
          <div style="font-size:15px; font-weight:600; margin-bottom:8px;">Watchlist vide</div>
          <div style="font-size:13px;">Clique sur "＋ Ajouter une crypto" pour commencer.</div>
        </div>`;
      return;
    }

    // Charger prix, caches fast+deep et configs utilisateur en parallèle
    const [tickers, fastCaches, deepCaches] = await Promise.all([
      Promise.allSettled(items.map(it =>
        api(`/api/ticker/${encodeURIComponent(it.symbol)}`).catch(() => null)
      )),
      Promise.allSettled(items.map(it =>
        api(`/api/optimization/cache?symbol=${encodeURIComponent(it.symbol)}&timeframe=${it.timeframe}&mode=fast`).catch(() => null)
      )),
      Promise.allSettled(items.map(it =>
        api(`/api/optimization/cache?symbol=${encodeURIComponent(it.symbol)}&timeframe=${it.timeframe}&mode=deep`).catch(() => null)
      )),
    ]);

    container.innerHTML = `<div class="watchlist-grid" id="wl-grid"></div>`;
    const grid = document.getElementById("wl-grid");

    items.forEach((item, i) => {
      const ticker    = tickers[i].status    === "fulfilled" ? tickers[i].value    : null;
      const fastRaw   = fastCaches[i].status === "fulfilled" ? fastCaches[i].value : null;
      const deepRaw   = deepCaches[i].status === "fulfilled" ? deepCaches[i].value : null;
      // Préférer deep si disponible, sinon fast
      const cacheData = _nonEmpty(deepRaw) || _nonEmpty(fastRaw);
      const cacheMode = _nonEmpty(deepRaw) ? "deep" : (_nonEmpty(fastRaw) ? "fast" : null);

      const div = document.createElement("div");
      div.id = `wl-card-${_symKey(item.symbol)}`;
      div.innerHTML = _renderWatchlistCard(item, cacheData, cacheMode, ticker);
      grid.appendChild(div);
    });

  } catch (e) {
    container.innerHTML = `<div class="card"><p style="color:var(--red);">Erreur : ${_esc(e.message)}</p></div>`;
  }
}

// ─── Rendu d'une carte ────────────────────────────────────────────────────────

function _renderWatchlistCard(item, cacheData, cacheMode, ticker) {
  const sym      = item.symbol;
  const price    = ticker?.last ?? ticker?.price ?? null;
  const change   = ticker?.change ?? ticker?.percentage ?? null;
  const changeColor = change >= 0 ? "var(--green)" : "var(--red)";

  // Meilleure stratégie depuis le cache
  let bestStratHtml = `
    <div style="font-size:12px; color:var(--text-secondary); margin:8px 0;">
      Non analysé
      <span class="tooltip" data-tip="Clique sur 'Rapide' pour tester 10 stratégies (~15s) ou 'Approfondi' pour une analyse complète (~2min).">?</span>
    </div>`;

  if (cacheData) {
    const best = _getBestStrategy(cacheData);
    if (best) {
      const perf    = _stratPerfClass(best.score);
      const retPct  = best.metrics?.total_return ?? 0;
      const wr      = best.metrics?.win_rate ?? 0;
      const modeTag = cacheMode === "deep"
        ? `<span style="font-size:9px; background:rgba(88,166,255,.2); color:var(--accent); border:1px solid var(--accent); border-radius:4px; padding:1px 5px; margin-left:4px;">approfondi</span>`
        : `<span style="font-size:9px; color:var(--text-muted); margin-left:4px;">rapide</span>`;
      bestStratHtml = `
        <div class="strat-row ${perf}" style="margin:8px 0;">
          <span class="strat-name" style="font-size:12px;">🏆 ${_esc(best.name)}${modeTag}</span>
          <span class="strat-stats">
            <span style="color:${retPct >= 0 ? "var(--green)" : "var(--red)"}; font-weight:700;">
              ${retPct >= 0 ? "+" : ""}${retPct.toFixed(1)}%
            </span>
            <span style="color:var(--text-secondary);">${wr.toFixed(0)}% WR</span>
          </span>
        </div>`;
    }
  }

  return `
    <div class="watchlist-card">
      <div style="display:flex; justify-content:space-between; align-items:flex-start;">
        <div>
          <div class="wl-symbol">${_esc(sym)}</div>
          ${price !== null
            ? `<div class="wl-price">${_formatPrice(price)}</div>
               ${change !== null
                 ? `<div style="font-size:12px; color:${changeColor};">
                      ${change >= 0 ? "▲" : "▼"} ${Math.abs(change).toFixed(2)}% 24h
                    </div>`
                 : ""}`
            : `<div class="wl-price" style="color:var(--text-muted);">—</div>`}
        </div>
        <button onclick="removeFromWatchlist('${_esc(sym)}')"
                style="background:none; border:none; color:var(--text-muted); cursor:pointer; font-size:18px; line-height:1;"
                title="Retirer de la watchlist">✕</button>
      </div>

      ${bestStratHtml}

      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-top:10px;">
        <button class="btn btn-secondary" style="font-size:11px; padding:4px 10px;"
                onclick="runWatchlistAnalysis('${_esc(sym)}', '${_esc(item.timeframe)}', this, false)">
          ${cacheData ? "🔄 Rapide" : "🔍 Rapide"}
          <span class="tooltip" data-tip="Mode rapide : 3 combinaisons par stratégie, ~15 secondes. Bon pour un premier aperçu.">?</span>
        </button>
        <button class="btn btn-secondary" style="font-size:11px; padding:4px 10px; border-color:var(--accent);"
                onclick="runWatchlistAnalysis('${_esc(sym)}', '${_esc(item.timeframe)}', this, true)">
          🔬 Approfondi
          <span class="tooltip" data-tip="Mode approfondi : jusqu'à 27 combinaisons par stratégie, ~2 minutes. Trouve les meilleurs paramètres sur 2.7 ans de données.">?</span>
        </button>
        <button class="btn btn-secondary" style="font-size:11px; padding:4px 10px;"
                onclick="toggleWatchlistDetail('${_esc(sym)}')">
          📊 Voir stratégies
        </button>
      </div>

      <!-- Zone de détail expandable -->
      <div id="wl-detail-${_symKey(sym)}" style="display:none; margin-top:12px; border-top:1px solid var(--border); padding-top:12px;"></div>
      <!-- Zone de progression de l'analyse -->
      <div id="wl-progress-${_symKey(sym)}"></div>
    </div>`;
}

// ─── Détail d'une carte (classement des stratégies) ───────────────────────────

async function toggleWatchlistDetail(symbol) {
  const key      = _symKey(symbol);
  const detailEl = document.getElementById(`wl-detail-${key}`);
  if (!detailEl) return;

  if (detailEl.style.display !== "none") {
    detailEl.style.display = "none";
    return;
  }

  detailEl.style.display = "block";
  detailEl.innerHTML = `<div class="loading"><div class="spinner"></div>Chargement des stratégies…</div>`;

  try {
    // Charger cache (deep > fast) + configs utilisateur en parallèle
    const [fastRaw, deepRaw, userConfigs] = await Promise.all([
      api(`/api/optimization/cache?symbol=${encodeURIComponent(symbol)}&timeframe=1d&mode=fast`).catch(() => null),
      api(`/api/optimization/cache?symbol=${encodeURIComponent(symbol)}&timeframe=1d&mode=deep`).catch(() => null),
      api(`/api/config/${encodeURIComponent(symbol)}`).catch(() => []),
    ]);
    const cacheData = _nonEmpty(deepRaw) || _nonEmpty(fastRaw);

    if (!cacheData) {
      detailEl.innerHTML = `
        <div style="color:var(--text-secondary); font-size:12px; text-align:center; padding:8px;">
          Aucune analyse disponible.<br>
          <small>Clique sur "🔍 Rapide" ou "🔬 Approfondi" pour lancer l'optimisation.</small>
        </div>`;
      return;
    }
    detailEl.innerHTML = _renderStrategyRanking(symbol, cacheData, userConfigs);
  } catch (e) {
    detailEl.innerHTML = `<div style="color:var(--red); font-size:12px;">Erreur : ${_esc(e.message)}</div>`;
  }
}

function _renderStrategyRanking(symbol, cacheData, userConfigs = []) {
  // Indexer les configs utilisateur par strategy_name
  const userMap = {};
  (userConfigs || []).forEach(c => { userMap[c.strategy_name] = c; });

  const sorted = Object.entries(cacheData)
    .map(([key, d]) => ({
      key,
      name:    d.params_label || (State.strategies?.[key]?.name) || key,
      score:   d.score ?? 0,
      metrics: d.metrics ?? {},
      params:  d.params ?? {},
    }))
    .filter(d => d.metrics.total_trades >= 1)
    .sort((a, b) => b.score - a.score);

  if (!sorted.length) {
    return `<div style="color:var(--text-secondary); font-size:12px;">Aucun résultat utilisable.</div>`;
  }

  const rows = sorted.map(d => {
    const perfClass = _stratPerfClass(d.score);
    const retPct    = d.metrics.total_return ?? 0;
    const wr        = d.metrics.win_rate ?? 0;
    const sharpe    = d.metrics.sharpe_ratio ?? 0;
    const trades    = d.metrics.total_trades ?? 0;
    const retColor  = retPct >= 0 ? "var(--green)" : "var(--red)";
    const hasCustom = !!userMap[d.key];
    const customBadge = hasCustom
      ? `<span class="wl-badge-custom" title="Paramètres personnalisés sauvegardés">⚙️ perso</span>`
      : "";
    // Params à utiliser (perso > auto)
    const activeParams = hasCustom ? userMap[d.key].params : d.params;
    const activeSl     = hasCustom ? userMap[d.key].sl_pct : 3.0;
    const activeTp     = hasCustom ? userMap[d.key].tp_pct : 6.0;

    return `
      <div class="strat-row ${perfClass}" id="wl-row-${_symKey(symbol)}-${d.key}">
        <span class="strat-name">${_esc(d.name)}${customBadge}</span>
        <span class="strat-stats" style="gap:8px; flex-wrap:wrap;">
          <span title="Rendement total" style="color:${retColor}; font-weight:700;">
            ${retPct >= 0 ? "+" : ""}${retPct.toFixed(1)}%
          </span>
          <span title="Win Rate" style="color:var(--text-secondary);">${wr.toFixed(0)}% WR</span>
          <span title="Sharpe Ratio" style="color:var(--text-secondary);">S:${sharpe.toFixed(1)}</span>
          <span title="Nb trades" style="color:var(--text-muted); font-size:10px;">${trades}T</span>
        </span>
        <div style="display:flex; gap:4px; margin-left:4px; flex-shrink:0;">
          <button class="btn btn-secondary" style="font-size:10px; padding:3px 8px;"
                  title="Éditer les paramètres de cette stratégie"
                  data-sym="${_esc(symbol)}" data-key="${d.key}"
                  data-params="${_esc(JSON.stringify(activeParams))}"
                  data-sl="${activeSl}" data-tp="${activeTp}"
                  onclick="toggleEditPanel(this)">
            ✏️
          </button>
          <button class="btn btn-primary" style="font-size:10px; padding:3px 8px;"
                  title="Lancer la surveillance paper trading"
                  data-sym="${_esc(symbol)}" data-key="${d.key}"
                  data-params="${_esc(JSON.stringify(activeParams))}"
                  data-metrics="${_esc(JSON.stringify(d.metrics))}"
                  data-sl="${activeSl}" data-tp="${activeTp}"
                  onclick="showWatchModal(this)">
            ▶ Surveiller
          </button>
        </div>
      </div>
      <div id="wl-edit-${_symKey(symbol)}-${d.key}" style="display:none;"></div>`;
  }).join("");

  return `
    <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px; display:flex; align-items:center; gap:6px;">
      Classement des stratégies
      <span class="tooltip" data-tip="Score = Sharpe×0.5 + Rendement×0.3 − Drawdown×0.2. Vert > 0.5 (excellent), Orange 0–0.5 (correct), Rouge ≤ 0 (perd de l'argent). ✏️ pour ajuster les paramètres, ▶ pour surveiller en paper trading.">?</span>
    </div>
    ${rows}
    <div style="font-size:10px; color:var(--text-muted); margin-top:8px;">
      🟢 excellent &nbsp; 🟠 correct &nbsp; 🔴 insuffisant
    </div>`;
}

// ─── Analyse SSE (Rapide ou Approfondi) ──────────────────────────────────────

async function runWatchlistAnalysis(symbol, timeframe, btn, deep = false) {
  const key        = _symKey(symbol);
  const progressEl = document.getElementById(`wl-progress-${key}`);
  if (!progressEl) return;

  if (btn) { btn.disabled = true; }

  const total   = 10;
  let completed = 0;
  const modeLabel = deep ? "approfondi (~2 min)…" : "rapide (~15 s)…";

  progressEl.innerHTML = `
    <div style="margin-top:10px; font-size:12px; color:var(--text-secondary);">
      <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
        <span>Analyse ${modeLabel}</span>
        <span id="wl-prog-count-${key}">0/${total}</span>
      </div>
      <div class="multitf-bar-bg">
        <div class="multitf-bar" id="wl-prog-bar-${key}" style="width:0%;"></div>
      </div>
    </div>`;

  const params = new URLSearchParams({
    symbol, timeframe: "1d", limit: deep ? 1000 : 500,
    initial_capital: 1000, risk_per_trade: 2,
    stop_loss_pct: 3, take_profit_pct: 6, deep,
  });

  const allResults = {};
  const evtSource  = new EventSource(`/api/optimize/all/stream?${params}`);
  const cacheMode  = deep ? "deep" : "fast";

  evtSource.onmessage = async (event) => {
    let data;
    try { data = JSON.parse(event.data); } catch { return; }

    if (data.type === "strategy_done" && data.result) {
      completed++;
      allResults[data.strategy] = data.result;
      const pct     = Math.round(completed / total * 100);
      const barEl   = document.getElementById(`wl-prog-bar-${key}`);
      const countEl = document.getElementById(`wl-prog-count-${key}`);
      if (barEl)   barEl.style.width   = pct + "%";
      if (countEl) countEl.textContent = `${completed}/${total}`;

    } else if (data.type === "complete") {
      evtSource.close();
      // Sauvegarder en cache (mode correspondant)
      await api("/api/optimization/cache", {
        method: "POST",
        body: JSON.stringify({ symbol, timeframe: "1d", mode: cacheMode, results: allResults }),
      }).catch(() => {});

      progressEl.innerHTML = "";
      if (btn) { btn.disabled = false; }
      // Re-rendre la carte avec les nouvelles données
      const cardEl = document.getElementById(`wl-card-${key}`);
      if (cardEl) {
        let ticker = null;
        try { ticker = await api(`/api/ticker/${encodeURIComponent(symbol)}`); } catch {}
        const item = (await api("/api/watchlist")).find(i => i.symbol === symbol);
        if (item) cardEl.innerHTML = _renderWatchlistCard(item, allResults, cacheMode, ticker);
      }
    }
  };

  evtSource.onerror = () => {
    evtSource.close();
    if (progressEl) progressEl.innerHTML = `<div style="color:var(--orange); font-size:12px; margin-top:6px;">Connexion interrompue. Vérifie que le serveur est démarré.</div>`;
    if (btn) { btn.disabled = false; }
  };
}

// ─── Modal "Surveiller" ───────────────────────────────────────────────────────

// Stockage temporaire pour la session en cours de création (évite JSON dans onclick)
let _wlCurrentModal = null;

function showWatchModal(btn) {
  const symbol   = btn.dataset.sym;
  const stratKey = btn.dataset.key;
  const slPct    = parseFloat(btn.dataset.sl || 3);
  const tpPct    = parseFloat(btn.dataset.tp || 6);
  let params  = {};
  let metrics = {};
  try { params  = JSON.parse(btn.dataset.params  || "{}"); } catch {}
  try { metrics = JSON.parse(btn.dataset.metrics || "{}"); } catch {}

  // Stocker pour _startWatchSession()
  _wlCurrentModal = { symbol, stratKey, params };

  const stratName = (State.strategies?.[stratKey]?.name) || stratKey;
  const retPct    = metrics.total_return ?? 0;
  const wr        = metrics.win_rate ?? 0;
  const sharpe    = metrics.sharpe_ratio ?? 0;
  const retColor  = retPct >= 0 ? "var(--green)" : "var(--red)";

  // Fermer modal existant
  document.getElementById("wl-modal-overlay")?.remove();

  const overlay = document.createElement("div");
  overlay.id        = "wl-modal-overlay";
  overlay.className = "wl-modal-overlay";
  overlay.innerHTML = `
    <div class="wl-modal">
      <button class="wl-modal-close" onclick="document.getElementById('wl-modal-overlay').remove()">✕</button>
      <div class="wl-modal-title">▶ Surveiller ${_esc(symbol)}</div>
      <div class="wl-modal-sub">${_esc(stratName)}</div>

      <div class="wl-modal-perf">
        <div><span>Rendement</span><br><strong style="color:${retColor};">${retPct >= 0 ? "+" : ""}${retPct.toFixed(1)}%</strong></div>
        <div><span>Win Rate</span><br><strong>${wr.toFixed(0)}%</strong></div>
        <div><span>Sharpe</span><br><strong>${sharpe.toFixed(2)}</strong></div>
      </div>

      <div class="wl-field-row">
        <div class="wl-field">
          <label>
            Stop-Loss %
            <span class="tooltip" data-tip="Si le prix baisse de ce pourcentage depuis ton entrée, la position est automatiquement fermée pour limiter les pertes.">?</span>
          </label>
          <input type="number" id="wm-sl" value="${slPct}" min="0.5" max="20" step="0.5" style="width:100%;">
        </div>
        <div class="wl-field">
          <label>
            Take-Profit %
            <span class="tooltip" data-tip="Si le prix monte de ce pourcentage depuis ton entrée, la position est fermée automatiquement pour sécuriser les gains.">?</span>
          </label>
          <input type="number" id="wm-tp" value="${tpPct}" min="1" max="50" step="0.5" style="width:100%;">
        </div>
      </div>

      <div class="wl-field">
        <label>
          Timeframe
          <span class="tooltip" data-tip="Fréquence d'analyse. 1d = une bougie par jour, vérification toutes les 30min. 4h = toutes les 15min. 1h = toutes les 5min.">?</span>
        </label>
        <select id="wm-tf" style="width:100%; padding:8px 10px; background:var(--bg-elevated); border:1px solid var(--border); border-radius:6px; color:var(--text-primary);">
          <option value="1h">1h — Intraday actif</option>
          <option value="4h">4h — Swing trading</option>
          <option value="1d" selected>1d — Position (recommandé)</option>
        </select>
      </div>

      <div class="wl-field">
        <label>
          Capital de départ (papier) — $
          <span class="tooltip" data-tip="Capital virtuel utilisé pour simuler les trades. Aucun argent réel n'est engagé.">?</span>
        </label>
        <input type="number" id="wm-capital" value="1000" min="100" max="100000" step="100" style="width:100%;">
      </div>

      <div style="display:flex; gap:10px; margin-top:20px;">
        <button class="btn btn-secondary" style="flex:1;" onclick="document.getElementById('wl-modal-overlay').remove()">
          Annuler
        </button>
        <button class="btn btn-primary" style="flex:2;" onclick="_startWatchSession()">
          ▶ Lancer la surveillance
        </button>
      </div>
    </div>`;

  // Fermer en cliquant sur l'overlay
  overlay.addEventListener("click", e => {
    if (e.target === overlay) overlay.remove();
  });
  document.body.appendChild(overlay);
}

async function _startWatchSession() {
  if (!_wlCurrentModal) return;
  const { symbol, stratKey, params } = _wlCurrentModal;
  const sl      = parseFloat(document.getElementById("wm-sl")?.value || 3);
  const tp      = parseFloat(document.getElementById("wm-tp")?.value || 6);
  const tf      = document.getElementById("wm-tf")?.value || "1d";
  const capital = parseFloat(document.getElementById("wm-capital")?.value || 1000);

  const stratName   = (State.strategies?.[stratKey]?.name) || stratKey;
  const sessionName = `${symbol} — ${stratName}`;

  document.getElementById("wl-modal-overlay")?.remove();

  try {
    await api("/api/paper/sessions", {
      method: "POST",
      body: JSON.stringify({
        name:            sessionName,
        symbol,
        timeframe:       tf,
        strategy_name:   stratKey,
        strategy_params: params,
        initial_capital: capital,
        stop_loss_pct:   sl / 100,
        take_profit_pct: tp / 100,
      }),
    });
    navigate("paper");
  } catch (e) {
    alert("Erreur lors du démarrage : " + e.message);
  }
}

// ─── Édition des paramètres ───────────────────────────────────────────────────

function toggleEditPanel(btn) {
  const symbol   = btn.dataset.sym;
  const stratKey = btn.dataset.key;
  const slPct    = parseFloat(btn.dataset.sl || 3);
  const tpPct    = parseFloat(btn.dataset.tp || 6);
  let params = {};
  try { params = JSON.parse(btn.dataset.params || "{}"); } catch {}

  const panelId = `wl-edit-${_symKey(symbol)}-${stratKey}`;
  const panelEl = document.getElementById(panelId);
  if (!panelEl) return;

  if (panelEl.style.display !== "none") {
    panelEl.style.display = "none";
    return;
  }

  const defs = STRATEGY_PARAM_DEFS[stratKey] || [];

  const paramFields = defs.map(def => {
    const val = params[def.key] ?? (def.type === "int" ? def.min : (def.options?.[0]?.v ?? def.options?.[0]));
    if (def.type === "select") {
      const opts = def.options.map(o => {
        const v = typeof o === "string" ? o : o.v;
        const l = typeof o === "string" ? o : o.l;
        const sel = String(val) === String(v) ? "selected" : "";
        return `<option value="${_esc(String(v))}" ${sel}>${_esc(l)}</option>`;
      }).join("");
      return `
        <div class="wl-edit-param">
          <label>${_esc(def.label)}</label>
          <select id="ep-${stratKey}-${def.key}" style="width:100%; padding:6px 8px; background:var(--bg-elevated); border:1px solid var(--border); border-radius:5px; color:var(--text-primary); font-size:12px;">
            ${opts}
          </select>
        </div>`;
    }
    return `
      <div class="wl-edit-param">
        <label>
          ${_esc(def.label)}
          <span class="wl-range-val" id="epv-${stratKey}-${def.key}">${val}</span>
        </label>
        <input type="range" id="ep-${stratKey}-${def.key}"
               min="${def.min}" max="${def.max}" step="${def.step || 1}" value="${val}"
               oninput="document.getElementById('epv-${stratKey}-${def.key}').textContent=this.value">
      </div>`;
  }).join("");

  panelEl.style.display = "block";
  panelEl.innerHTML = `
    <div class="wl-edit-panel">
      <div style="font-size:12px; font-weight:700; margin-bottom:10px; color:var(--accent);">
        ✏️ Paramètres personnalisés
        <span class="tooltip" data-tip="Ajuste les paramètres de la stratégie pour cette crypto spécifiquement. Les valeurs sauvegardées seront utilisées lors du paper trading.">?</span>
      </div>

      ${paramFields || `<div style="color:var(--text-secondary); font-size:12px;">Pas de paramètres éditables pour cette stratégie.</div>`}

      <div class="wl-field-row" style="margin-top:10px;">
        <div class="wl-field">
          <label>Stop-Loss %</label>
          <input type="number" id="ep-${stratKey}-sl" value="${slPct}" min="0.5" max="20" step="0.5"
                 style="width:100%; font-size:12px;">
        </div>
        <div class="wl-field">
          <label>Take-Profit %</label>
          <input type="number" id="ep-${stratKey}-tp" value="${tpPct}" min="1" max="50" step="0.5"
                 style="width:100%; font-size:12px;">
        </div>
      </div>

      <div style="display:flex; gap:8px; margin-top:12px; flex-wrap:wrap;">
        <button class="btn btn-primary" style="font-size:11px; padding:5px 14px;"
                onclick="_saveEditedParams('${_esc(symbol)}', '${stratKey}')">
          💾 Sauvegarder
        </button>
        <button class="btn btn-secondary" style="font-size:11px; padding:5px 14px;"
                onclick="_resetEditedParams('${_esc(symbol)}', '${stratKey}')">
          🗑️ Réinitialiser
        </button>
        <button class="btn btn-secondary" style="font-size:11px; padding:5px 14px;"
                onclick="document.getElementById('${panelId}').style.display='none'">
          Fermer
        </button>
      </div>
    </div>`;
}

async function _saveEditedParams(symbol, stratKey) {
  const defs = STRATEGY_PARAM_DEFS[stratKey] || [];
  const params = {};
  defs.forEach(def => {
    const el  = document.getElementById(`ep-${stratKey}-${def.key}`);
    if (!el) return;
    params[def.key] = def.type === "int" ? parseInt(el.value) : el.value;
  });
  const sl = parseFloat(document.getElementById(`ep-${stratKey}-sl`)?.value || 3);
  const tp = parseFloat(document.getElementById(`ep-${stratKey}-tp`)?.value || 6);

  try {
    await api(`/api/config/${encodeURIComponent(symbol)}/${stratKey}`, {
      method: "POST",
      body: JSON.stringify({ params, sl_pct: sl, tp_pct: tp }),
    });
    // Rafraîchir le détail de la carte
    const detailEl = document.getElementById(`wl-detail-${_symKey(symbol)}`);
    if (detailEl && detailEl.style.display !== "none") {
      detailEl.style.display = "none";
      await toggleWatchlistDetail(symbol);
    }
  } catch (e) {
    alert("Erreur sauvegarde : " + e.message);
  }
}

async function _resetEditedParams(symbol, stratKey) {
  if (!confirm("Réinitialiser aux paramètres optimaux calculés automatiquement ?")) return;
  try {
    await api(`/api/config/${encodeURIComponent(symbol)}/${stratKey}`, { method: "DELETE" });
    const detailEl = document.getElementById(`wl-detail-${_symKey(symbol)}`);
    if (detailEl && detailEl.style.display !== "none") {
      detailEl.style.display = "none";
      await toggleWatchlistDetail(symbol);
    }
  } catch (e) {
    alert("Erreur reset : " + e.message);
  }
}

// ─── Actions ─────────────────────────────────────────────────────────────────

async function removeFromWatchlist(symbol) {
  if (!confirm(`Retirer ${symbol} de la watchlist ?`)) return;
  try {
    await api(`/api/watchlist/${encodeURIComponent(symbol)}`, { method: "DELETE" });
    await _loadWatchlist();
  } catch (e) {
    alert("Erreur : " + e.message);
  }
}

// ─── Popup "Ajouter une crypto" ───────────────────────────────────────────────

function showAddCryptoPopup(btn) {
  const existing = document.getElementById("add-crypto-popup");
  if (existing) { existing.remove(); return; }

  const popup = document.createElement("div");
  popup.id        = "add-crypto-popup";
  popup.className = "add-crypto-popup";

  // Filtrer les cryptos déjà dans la watchlist, limiter à 20
  const available = POPULAR_SYMBOLS
    .filter(s => !_wlSymbols.includes(s.symbol))
    .slice(0, 20);

  const popularHtml = available.length ? available.map(s => `
    <div class="add-crypto-option" onclick="addCryptoToWatchlist('${s.symbol}')">
      <span style="font-size:16px; min-width:24px; text-align:center;">${s.icon}</span>
      <div style="flex:1; min-width:0;">
        <div style="font-weight:600; font-size:13px;">${s.symbol}</div>
        <div style="font-size:11px; color:var(--text-secondary);">${s.name}</div>
      </div>
    </div>`).join("")
  : `<div style="font-size:12px; color:var(--text-secondary); padding:8px 0;">
       Toutes les cryptos populaires sont déjà dans ta watchlist.
     </div>`;

  popup.innerHTML = `
    <div style="font-size:11px; color:var(--text-secondary); margin-bottom:8px; font-weight:600; text-transform:uppercase; letter-spacing:.05em;">
      Cryptos populaires — par market cap
    </div>
    <div style="max-height:320px; overflow-y:auto; margin-bottom:4px;">
      ${popularHtml}
    </div>
    <div style="border-top:1px solid var(--border); margin:8px 0; padding-top:8px;">
      <div style="font-size:11px; color:var(--text-secondary); margin-bottom:6px;">Autre paire :</div>
      <div style="display:flex; gap:6px;">
        <input type="text" id="add-crypto-custom" class="input" placeholder="BTC/USDT"
               style="flex:1; font-size:12px;" onkeydown="if(event.key==='Enter') addCryptoToWatchlist(this.value)">
        <button class="btn btn-primary" style="font-size:12px; padding:4px 10px;"
                onclick="addCryptoToWatchlist(document.getElementById('add-crypto-custom').value)">OK</button>
      </div>
    </div>`;

  btn.parentElement.appendChild(popup);

  setTimeout(() => {
    document.addEventListener("click", function close(e) {
      if (!popup.contains(e.target) && e.target !== btn) {
        popup.remove();
        document.removeEventListener("click", close);
      }
    });
  }, 50);
}

async function addCryptoToWatchlist(symbol) {
  symbol = (symbol || "").trim().toUpperCase();
  if (!symbol) return;
  if (!symbol.includes("/")) symbol = symbol + "/USDT";

  const popup = document.getElementById("add-crypto-popup");
  if (popup) popup.remove();

  try {
    await api("/api/watchlist", {
      method: "POST",
      body: JSON.stringify({ symbol, timeframe: "1d" }),
    });
    await _loadWatchlist();
  } catch (e) {
    alert("Erreur : " + e.message);
  }
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function _symKey(symbol) {
  return symbol.replace(/[^a-zA-Z0-9]/g, "_");
}

function _esc(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function _formatPrice(price) {
  if (price === null || price === undefined) return "—";
  if (price >= 1000) return price.toLocaleString("fr-FR", { maximumFractionDigits: 2 });
  if (price >= 1)    return price.toFixed(4);
  return price.toFixed(6);
}

function _nonEmpty(obj) {
  return (obj && typeof obj === "object" && Object.keys(obj).length > 0) ? obj : null;
}

function _getBestStrategy(cacheData) {
  const entries = Object.entries(cacheData)
    .map(([key, d]) => ({
      key,
      name:    d.params_label || (State.strategies?.[key]?.name) || key,
      score:   d.score ?? 0,
      metrics: d.metrics ?? {},
      params:  d.params ?? {},
    }))
    .filter(d => (d.metrics.total_trades ?? 0) >= 1)
    .sort((a, b) => b.score - a.score);
  return entries[0] || null;
}

function _stratPerfClass(score) {
  if (score > 0.5) return "strat-green";
  if (score > 0)   return "strat-orange";
  return "strat-red";
}

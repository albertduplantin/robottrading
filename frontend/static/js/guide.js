/**
 * guide.js — Wizard "Guide Rapide" en 5 étapes
 *
 * Permet à un débutant complet de :
 * 1. Choisir une crypto
 * 2. Analyser ~2.7 ans de données automatiquement (10 stratégies)
 * 3. Voir le classement des stratégies + le signal actuel
 * 4. Calculer son niveau de risque
 * 5. Lancer un combo optimal et voir les résultats
 */

// ─── État du Wizard ───────────────────────────────────────────────────────────

const GuideState = {
  step: 1,
  symbol: "BTC/USDT",
  capital: 500,
  optimizedResults: null,  // Réponse complète de /api/optimize/all
  comboResults: null,      // Résultat du backtest combo final
  comboSelection: null,    // Set — stratégies incluses dans le combo
  consensusLevel: 0.40,    // Seuil de consensus (0 = laxiste, 1 = unanimité)
  deepSearch: false,       // Recherche approfondie (grille complète vs rapide)
  multitfResults: null,    // { strategy: { "1h": metrics, "4h": metrics, "1d": metrics } }
  selectedStrategy: null,  // Stratégie recommandée par l'analyse multi-TF (ex: "supertrend")
  selectedTimeframe: null, // Timeframe recommandé (ex: "4h")
  _apiCache: null,         // Cache pré-chargé depuis le serveur { "symbol_mode": {symbol, results, timestamp} }
};

const GUIDE_STEPS = [
  { num: 1, label: "Choisir" },
  { num: 2, label: "Analyser" },
  { num: 3, label: "Résultats" },
  { num: 4, label: "Risque" },
  { num: 5, label: "Lancer" },
];

const SYMBOLS_INFO = {
  "BTC/USDT": { icon: "₿", name: "Bitcoin",  full: "BTC/USDT", color: "#f7931a" },
  "ETH/USDT": { icon: "Ξ", name: "Ethereum", full: "ETH/USDT", color: "#627eea" },
  "BNB/USDT": { icon: "◈", name: "BNB",      full: "BNB/USDT", color: "#f3ba2f" },
  "SOL/USDT": { icon: "◎", name: "Solana",   full: "SOL/USDT", color: "#9945ff" },
};

const STRATEGY_LABELS = {
  rsi:          { name: "RSI",          icon: "📉", type: "Mean Reversion" },
  ma_crossover: { name: "MA Crossover", icon: "✂️", type: "Trend Following" },
  macd:         { name: "MACD",         icon: "📊", type: "Trend Following" },
  bollinger:    { name: "Bollinger",    icon: "🎯", type: "Mean Reversion" },
  stoch_rsi:    { name: "Stoch RSI",    icon: "🔀", type: "Mean Reversion" },
  supertrend:   { name: "Supertrend",   icon: "🏄", type: "Trend Following" },
  adx:          { name: "ADX",          icon: "💪", type: "Tendance Forte" },
  ichimoku:     { name: "Ichimoku",     icon: "☁️", type: "Multi-composantes" },
  vwap_zscore:  { name: "VWAP Z-Score", icon: "📐", type: "Statistique" },
  linreg:       { name: "Régression",   icon: "📏", type: "Quantitatif" },
};

// Explications pédagogiques en français pour chaque stratégie
const STRATEGY_DESCRIPTIONS = {
  rsi: {
    what: "Le RSI mesure si un actif est <em>trop vendu</em> (panique excessive → opportunité d'achat) ou <em>trop acheté</em> (euphorie → signal de vente). Il part du principe que les marchés exagèrent toujours dans un sens puis corrigent.",
    when_works: "Marchés qui oscillent sans tendance forte (dit \"en range\"). Idéal sur BTC/ETH pendant les phases de consolidation.",
    when_fails: "Marchés en tendance forte (bull run ou bear market). Le RSI peut rester en zone extrême très longtemps — vendre un bull run parce que le RSI est \"trop haut\" est une erreur classique.",
  },
  ma_crossover: {
    what: "Suit deux moyennes mobiles (une rapide, une lente). Quand la rapide passe <strong>au-dessus</strong> de la lente → tendance haussière → on achète. Quand elle passe <strong>en-dessous</strong> → on vend. Très intuitif et populaire.",
    when_works: "Excellente pendant les grandes tendances (Bitcoin ×10, crash COVID…). Capture les gros mouvements.",
    when_fails: "Marchés latéraux. La stratégie donne plein de faux signaux (on achète juste avant de rebaisser, et vice-versa) — les traders appellent ça des \"whipsaws\".",
  },
  macd: {
    what: "Le MACD mesure la <em>momentum</em> : est-ce que l'élan haussier ou baissier s'accélère ou ralentit ? Il achète quand la tendance court terme accélère au-dessus de sa moyenne, et vend dans le cas contraire.",
    when_works: "Marchés en tendance modérée avec des points d'entrée et sortie bien définis. Souvent utilisé en confirmation avec d'autres indicateurs.",
    when_fails: "Marchés très volatils (gros gaps) ou sans direction. Le MACD réagit avec un léger retard (indicateur \"laggard\").",
  },
  bollinger: {
    what: "Trace des bandes au-dessus et en-dessous du prix. La logique : le prix revient toujours vers sa moyenne. Toucher la bande basse = prix anormalement bas → achat. Toucher la bande haute = prix anormalement haut → vente.",
    when_works: "Marchés calmes qui oscillent régulièrement. Le prix \"rebondit\" entre les deux bandes comme une balle.",
    when_fails: "Tendances fortes : le prix peut \"marcher\" le long d'une bande pendant des semaines. Acheter chaque fois que la bande basse est touchée pendant un bear market = catastrophe.",
  },
  stoch_rsi: {
    what: "Combine RSI et Stochastique pour un signal plus sensible. Là où le RSI met du temps à réagir, le Stoch RSI capte les renversements de court terme plus tôt. Plus de signaux, mais aussi plus risqués.",
    when_works: "Marchés actifs avec des cycles courts. Timeframes inférieurs au jour (1h, 4h).",
    when_fails: "Trop réactif : génère beaucoup de petits signaux parasites sur des marchés calmes. Convient mieux aux traders expérimentés.",
  },
  supertrend: {
    what: "Calcule une ligne de tendance basée sur la <em>volatilité réelle</em> (ATR). La règle est simple : prix au-dessus de la ligne → on est long (acheté). Prix en dessous → on est short (vendu). Idéal pour les débutants car très visuel.",
    when_works: "Excellente en tendance forte. C'est l'une des stratégies les plus fiables en crypto lors des grandes tendances directionnelles.",
    when_fails: "Marchés en zigzag : la ligne change trop souvent de côté, générant des allers-retours coûteux.",
  },
  adx: {
    what: "L'ADX mesure la <strong>force</strong> de la tendance (pas sa direction). Il n'ouvre une position que quand la tendance est suffisamment forte (ADX > 25), ce qui évite d'entrer dans les phases de marché incertaines.",
    when_works: "Excellent <em>filtre</em> : en ne tradant que les tendances fortes, il évite les faux signaux. Idéal en combinaison avec d'autres stratégies.",
    when_fails: "Génère peu de trades, et peut rater des opportunités si le marché est souvent en range. L'ADX seul est moins adapté aux marchés crypto très volatils.",
  },
  ichimoku: {
    what: "Système japonais à 5 lignes simultanées créé par Hosoda en 1969 après 30 ans de recherche. Le <strong>«nuage de Kumo»</strong> représente les zones de support et résistance futures. Le signal clé : quand la ligne rapide (Tenkan) croise la ligne lente (Kijun) <em>au-dessus du nuage</em> → achat. C'est l'un des indicateurs les plus complets qui existent.",
    when_works: "Excellente en tendance claire avec un nuage épais (support/résistance solide). Très utilisée par les traders professionnels japonais et asiatiques sur le Forex et la crypto.",
    when_fails: "Marchés sans direction (range) : le Tenkan et le Kijun se croisent trop souvent. Nécessite beaucoup de données (~100 bougies minimum) et est difficile à lire sans expérience.",
  },
  vwap_zscore: {
    what: "Le VWAP est <strong>le prix de référence des fonds d'investissement</strong> — c'est la moyenne des prix pondérée par les volumes échangés. Le Z-Score mesure à quel point le prix s'en écarte statistiquement. En dessous de -2σ → le prix est anormalement bas → achat. Au-dessus de +2σ → anormalement haut → vente. C'est de la statistique appliquée au marché.",
    when_works: "Marchés liquides avec beaucoup de volume institutionnel (BTC, ETH). Très efficace sur les timeframes journaliers et hebdomadaires. Les fonds d'arbitrage utilisent ce type de signal.",
    when_fails: "En trend fort, le Z-Score peut rester extrême longtemps (vendre un BTC en bull run parce qu'il est \"trop haut\" statistiquement peut coûter cher). Moins adapté aux petites altcoins peu liquides.",
  },
  linreg: {
    what: "Applique la <strong>régression linéaire par moindres carrés (OLS)</strong> — la technique statistique de base de l'économétrie — pour trouver la droite de tendance «pure» des prix. Le signal vient du rebond sur les bandes (support/résistance statistique). Le <em>R²</em> mesure la qualité de la tendance : si R² < 30%, la stratégie s'abstient de trader.",
    when_works: "Marchés avec tendance stable et régulière. Le filtre R² est clé : il protège contre les marchés chaotiques. Très utilisée en finance quantitative et par les algorithmes de trading.",
    when_fails: "Marchés en retournement brutal (le modèle est trop lent à s'adapter). En période de très forte volatilité, les bandes s'élargissent beaucoup et les signaux se raréfient.",
  },
};

// ─── Cache persistant (API) ────────────────────────────────────────────────────

/**
 * Sauvegarde les résultats en base de données via l'API (remplace localStorage).
 * Appel fire-and-forget : pas d'await nécessaire aux points d'appel.
 */
function _saveGuideCache(symbol, deep, results) {
  api("/api/optimization/cache", {
    method: "POST",
    body: JSON.stringify({
      symbol,
      timeframe: "1d",
      mode: deep ? "deep" : "fast",
      results,
    }),
  }).catch(() => { /* silencieux */ });
}

/**
 * Retourne les données de cache pré-chargées depuis le serveur.
 * Le chargement asynchrone est effectué par _preFetchGuideCache().
 */
function _loadGuideCache(symbol, deep) {
  const key = `${symbol}_${deep ? "deep" : "fast"}`;
  return GuideState._apiCache?.[key] || null;
}

/**
 * Pré-charge le cache depuis le serveur et le stocke dans GuideState._apiCache.
 * À appeler avant de rendre l'étape 2.
 */
async function _preFetchGuideCache(symbol, deep) {
  try {
    const mode = deep ? "deep" : "fast";
    const data = await api(
      `/api/optimization/cache?symbol=${encodeURIComponent(symbol)}&timeframe=1d&mode=${mode}`
    );
    if (data && data.results && Object.keys(data.results).length > 0) {
      if (!GuideState._apiCache) GuideState._apiCache = {};
      const key = `${symbol}_${mode}`;
      GuideState._apiCache[key] = {
        symbol,
        results: data.results,
        timestamp: Date.now(),
      };
    }
  } catch { /* silencieux */ }
}

/**
 * Navigue vers l'étape 2 en pré-chargeant le cache serveur d'abord.
 */
async function goToStep2() {
  await _preFetchGuideCache(GuideState.symbol, GuideState.deepSearch);
  renderStep(2);
}

function _timeAgo(timestamp) {
  const minutes = Math.round((Date.now() - timestamp) / 60000);
  if (minutes < 1)  return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24)   return `il y a ${hours}h`;
  return `il y a ${Math.round(hours / 24)} jour(s)`;
}

function useGuideCache() {
  const cached = _loadGuideCache(GuideState.symbol, GuideState.deepSearch);
  if (!cached || !cached.results) return;
  GuideState.optimizedResults = {
    symbol: cached.symbol,
    timeframe: "1d",
    period_years: 1.4,
    results: cached.results,
    fromCache: true,
  };
  State.optimizedParams = {};
  Object.entries(cached.results).forEach(([name, d]) => {
    State.optimizedParams[name] = d.params;
  });
  renderStep(3);
}

// ─── Point d'entrée ───────────────────────────────────────────────────────────

function initGuidePage() {
  GuideState.step = 1;
  renderWizardProgress();
  renderStep(1);
}

// ─── Barre de progression ─────────────────────────────────────────────────────

function renderWizardProgress() {
  const container = document.getElementById("wizard-progress");
  if (!container) return;

  container.innerHTML = GUIDE_STEPS.map(s => {
    const isDone   = s.num < GuideState.step;
    const isActive = s.num === GuideState.step;
    const cls = isDone ? "done" : isActive ? "active" : "";
    return `
      <div class="wizard-step ${cls}">
        <div class="dot">${isDone ? "✓" : s.num}</div>
        <span class="step-label">${s.label}</span>
      </div>`;
  }).join("");
}

// ─── Dispatcher d'étapes ──────────────────────────────────────────────────────

function renderStep(n) {
  GuideState.step = n;
  renderWizardProgress();
  const content = document.getElementById("wizard-content");
  if (!content) return;

  switch (n) {
    case 1: renderStep1(content); break;
    case 2: renderStep2(content); break;
    case 3: renderStep3(content); break;
    case 4: renderStep4(content); break;
    case 5: renderStep5(content); break;
  }
}

// ─── ÉTAPE 1 — Choisir un actif ───────────────────────────────────────────────

function renderStep1(container) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">Étape 1 — Quelle crypto veux-tu analyser ?</div>
      <p style="color:var(--text-secondary); margin-bottom:16px; font-size:13px;">
        Clique sur une crypto pour la sélectionner. On va ensuite tester 10 stratégies
        sur ~2.7 ans de données historiques pour trouver la meilleure approche.
      </p>
      <div class="symbol-cards" id="guide-symbol-cards">
        ${Object.entries(SYMBOLS_INFO).map(([sym, info]) => `
          <div class="symbol-card ${sym === GuideState.symbol ? "selected" : ""}"
               onclick="guideSelectSymbol('${sym}')">
            <div class="sym-icon" style="color:${info.color};">${info.icon}</div>
            <div class="sym-name">${info.name}</div>
            <div class="sym-full">${info.full}</div>
            <div class="sym-price" id="guide-price-${sym.replace("/","_")}">—</div>
          </div>`).join("")}
      </div>
      <div class="wizard-nav">
        <button class="btn btn-primary" onclick="goToStep2()">
          Analyser ${GuideState.symbol} →
        </button>
      </div>
    </div>`;

  // Charger les prix actuels
  Object.keys(SYMBOLS_INFO).forEach(sym => loadSymbolPrice(sym));
}

async function loadSymbolPrice(sym) {
  try {
    const data = await api(`/api/ticker/${encodeURIComponent(sym)}`);
    const el = document.getElementById(`guide-price-${sym.replace("/","_")}`);
    if (el) el.textContent = formatPrice(data.price);
  } catch (e) { /* silencieux */ }
}

function guideSelectSymbol(sym) {
  GuideState.symbol = sym;
  // Mettre à jour les cartes
  document.querySelectorAll(".symbol-card").forEach((card, i) => {
    const s = Object.keys(SYMBOLS_INFO)[i];
    card.classList.toggle("selected", s === sym);
  });
  // Mettre à jour le bouton
  const btn = document.querySelector(".wizard-nav .btn-primary");
  if (btn) btn.textContent = `Analyser ${sym} →`;
}

// ─── ÉTAPE 2 — Analyse automatique ───────────────────────────────────────────

function renderStep2(container) {
  const modeLabel = GuideState.deepSearch ? "approfondie" : "rapide";
  const cached    = _loadGuideCache(GuideState.symbol, GuideState.deepSearch);

  const cacheBanner = cached ? `
    <div id="guide-cache-banner" style="display:flex; align-items:center; justify-content:space-between;
         flex-wrap:wrap; gap:8px; background:rgba(88,166,255,.08); border:1px solid var(--accent);
         border-radius:8px; padding:12px 14px; margin-bottom:16px; font-size:13px;">
      <div>
        <strong>📦 Résultats en cache</strong> — ${cached.symbol}, mode ${modeLabel}
        <span style="color:var(--text-muted); font-size:11px;"> (${_timeAgo(cached.timestamp)})</span>
      </div>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-primary" onclick="useGuideCache()" style="font-size:12px; padding:4px 12px;">
          Utiliser ces résultats →
        </button>
        <button class="btn btn-secondary"
                onclick="document.getElementById('guide-cache-banner').style.display='none'"
                style="font-size:12px; padding:4px 10px;">
          Recalculer
        </button>
      </div>
    </div>` : "";

  container.innerHTML = `
    <div class="card">
      ${cacheBanner}
      <div class="card-title">Étape 2 — Analyse automatique de ${GuideState.symbol}</div>
      <p style="color:var(--text-secondary); margin-bottom:20px; font-size:13px;">
        On va tester <strong>10 stratégies différentes</strong> sur
        <strong>~1.4 ans de données journalières</strong> de ${GuideState.symbol}
        pour trouver celle qui aurait été la plus rentable.<br><br>
        Le robot teste plusieurs combinaisons de paramètres pour chaque stratégie
        et retient la meilleure. Les résultats arrivent <strong>au fur et à mesure</strong>.
      </p>

      <!-- Barre de progression globale -->
      <div id="guide-progress-bar" style="display:none; margin-bottom:16px;">
        <div style="display:flex; justify-content:space-between; font-size:12px; color:var(--text-secondary); margin-bottom:6px;">
          <span id="guide-progress-text">0 / 10 stratégies analysées</span>
          <span id="guide-progress-pct">0%</span>
        </div>
        <div style="background:var(--border); border-radius:4px; height:8px; overflow:hidden;">
          <div id="guide-progress-fill"
               style="height:100%; width:0%; background:var(--accent); transition:width .4s ease; border-radius:4px;">
          </div>
        </div>
      </div>

      <div style="background:var(--bg-elevated); border-radius:8px; padding:16px; margin-bottom:20px;">
        <div style="font-size:12px; color:var(--text-secondary); margin-bottom:8px;">ANALYSE EN COURS</div>
        ${Object.entries(STRATEGY_LABELS).map(([k, v]) => `
          <div class="optimize-row" id="opt-row-${k}">
            <div class="opt-status" id="opt-status-${k}">⏸️</div>
            <div class="opt-name">${v.icon} ${v.name}</div>
            <div class="opt-score" id="opt-score-${k}">${v.type}</div>
            <div class="opt-return" id="opt-return-${k}">—</div>
          </div>`).join("")}
      </div>

      <div id="guide-analyze-status" style="display:none; color:var(--text-secondary); font-size:12px; margin-bottom:16px;">
        <div class="spinner" style="display:inline-block; width:14px; height:14px;"></div>
        Analyse en cours…
      </div>

      <!-- Console de diagnostic (masquée par défaut) -->
      <div id="guide-diag" style="display:none; background:#0d1117; border:1px solid var(--border);
           border-radius:6px; padding:10px; font-size:11px; font-family:monospace;
           color:#8b949e; max-height:120px; overflow-y:auto; margin-bottom:12px;">
      </div>

      <!-- Option : recherche approfondie -->
      <label style="display:flex; align-items:center; gap:10px; cursor:pointer;
                    background:var(--bg-elevated); border:1px solid var(--border);
                    border-radius:8px; padding:12px 14px; margin-bottom:16px;
                    font-size:13px; user-select:none;"
             onclick="GuideState.deepSearch = !GuideState.deepSearch; _updateDeepUI();">
        <input type="checkbox" id="guide-deep-checkbox"
               style="width:16px; height:16px; cursor:pointer; accent-color:var(--accent);"
               onchange="GuideState.deepSearch = this.checked; _updateDeepUI();"
               onclick="event.stopPropagation();">
        <div>
          <div style="font-weight:600; color:var(--text-primary);">🔬 Recherche approfondie</div>
          <div id="guide-deep-desc" style="color:var(--text-muted); font-size:11px; margin-top:2px;">
            Rapide : 3 combinaisons/stratégie (~15s) — suffisant pour débuter
          </div>
        </div>
      </label>

      <div class="wizard-nav">
        <button class="btn btn-secondary" onclick="renderStep(1)">← Retour</button>
        <button class="btn btn-primary" id="guide-analyze-btn" onclick="runGuideAnalysis()">
          🚀 Lancer l'analyse complète
        </button>
      </div>
    </div>`;

  // Synchroniser l'état de la checkbox si on revient à l'étape 2
  setTimeout(() => {
    const cb = document.getElementById("guide-deep-checkbox");
    if (cb) cb.checked = GuideState.deepSearch;
    _updateDeepUI();
  }, 0);
}

function _updateDeepUI() {
  const cb   = document.getElementById("guide-deep-checkbox");
  const desc = document.getElementById("guide-deep-desc");
  if (!desc) return;

  if (GuideState.deepSearch) {
    if (cb) cb.checked = true;
    desc.innerHTML = `<span style="color:var(--orange);">⚠️</span> Approfondie : jusqu'à 27 combinaisons/stratégie (~1-2 min) — résultats plus précis`;
  } else {
    if (cb) cb.checked = false;
    desc.textContent = "Rapide : 3 combinaisons/stratégie (~15s) — suffisant pour débuter";
  }

  // Le banner de cache se mettra à jour au prochain renderStep(2) — pas besoin ici
}

function diagLog(msg, color) {
  const d = document.getElementById("guide-diag");
  if (!d) return;
  d.style.display = "block";
  const ts = new Date().toLocaleTimeString("fr-FR");
  d.innerHTML += `<div style="color:${color||"#8b949e"};">[${ts}] ${msg}</div>`;
  d.scrollTop = d.scrollHeight;
}

function runGuideAnalysis() {
  const btn      = document.getElementById("guide-analyze-btn");
  const statusEl = document.getElementById("guide-analyze-status");
  const progressBar = document.getElementById("guide-progress-bar");

  btn.disabled = true;
  btn.textContent = "⏳ Analyse en cours…";
  statusEl.style.display = "block";
  statusEl.style.color = "var(--text-secondary)";
  statusEl.innerHTML = `<div class="spinner" style="display:inline-block;width:14px;height:14px;margin-right:6px;"></div>Téléchargement des données…`;

  // Afficher la barre de progression
  if (progressBar) progressBar.style.display = "block";
  _updateProgress(0, 10);

  // Marquer toutes les stratégies comme "en attente"
  Object.keys(STRATEGY_LABELS).forEach(k => {
    document.getElementById(`opt-status-${k}`).textContent = "⏳";
  });

  const allResults = {};
  let completed = 0;
  const total = Object.keys(STRATEGY_LABELS).length;

  // Paramètres en query string (EventSource = GET uniquement)
  const params = new URLSearchParams({
    symbol:          GuideState.symbol,
    timeframe:       "1d",
    limit:           500,
    initial_capital: GuideState.capital,
    risk_per_trade:  2.0,
    stop_loss_pct:   3.0,
    take_profit_pct: 6.0,
    deep:            GuideState.deepSearch,
  });

  const modeLabel = GuideState.deepSearch ? "approfondie" : "rapide";
  diagLog(`Connexion SSE → /api/optimize/all/stream (${GuideState.symbol}, 1d × 500, mode ${modeLabel})...`);

  const evtSource = new EventSource(`/api/optimize/all/stream?${params}`);

  evtSource.onopen = () => {
    diagLog("Connecté. Analyse des stratégies en cours…", "#3fb950");
    statusEl.innerHTML = `<div class="spinner" style="display:inline-block;width:14px;height:14px;margin-right:6px;"></div>Analyse en cours…`;
  };

  evtSource.onmessage = (event) => {
    let data;
    try { data = JSON.parse(event.data); } catch { return; }

    if (data.type === "strategy_done") {
      completed++;
      _updateProgress(completed, total);

      const k = data.strategy;
      const result = data.result;
      const statusEl2 = document.getElementById(`opt-status-${k}`);
      const scoreEl   = document.getElementById(`opt-score-${k}`);
      const returnEl  = document.getElementById(`opt-return-${k}`);

      if (result) {
        allResults[k] = result;
        const ret = result.metrics?.total_return ?? 0;
        statusEl2.textContent = "✅";
        scoreEl.textContent   = `Score: ${result.score?.toFixed(2)} | Sharpe: ${result.metrics?.sharpe_ratio?.toFixed(2)}`;
        returnEl.textContent  = `${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%`;
        returnEl.style.color  = ret >= 0 ? "var(--green)" : "var(--red)";
        diagLog(`✅ ${STRATEGY_LABELS[k]?.name || k} : ${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%`, "#3fb950");
      } else {
        statusEl2.textContent = "⚠️";
        scoreEl.textContent   = "Pas assez de trades";
        returnEl.textContent  = "—";
        diagLog(`⚠️ ${STRATEGY_LABELS[k]?.name || k} : pas assez de trades`, "#d29922");
      }

    } else if (data.type === "complete") {
      evtSource.close();

      // Sauvegarder les résultats en cache localStorage
      _saveGuideCache(GuideState.symbol, GuideState.deepSearch, allResults);

      GuideState.optimizedResults = {
        symbol:       GuideState.symbol,
        timeframe:    "1d",
        period_years: 1.4,
        results:      allResults,
      };
      State.optimizedParams = {};
      Object.entries(allResults).forEach(([name, d]) => {
        State.optimizedParams[name] = d.params;
      });

      statusEl.innerHTML  = "✅ Analyse terminée !";
      statusEl.style.color = "var(--green)";
      btn.textContent = "✅ Terminé";
      diagLog(`Analyse complète : ${Object.keys(allResults).length}/10 stratégies analysées.`, "#3fb950");

      setTimeout(() => renderStep(3), 800);

    } else if (data.type === "error") {
      evtSource.close();
      diagLog(`❌ Erreur serveur : ${data.message}`, "#f85149");
      statusEl.innerHTML  = `❌ ${data.message}`;
      statusEl.style.color = "var(--red)";
      btn.disabled = false;
      btn.textContent = "🚀 Réessayer";
    }
  };

  evtSource.onerror = () => {
    // Le serveur envoie des heartbeats toutes les 5s en mode approfondi.
    // Si onerror se déclenche, c'est une vraie erreur de connexion réseau.
    evtSource.close();

    if (completed >= total) {
      // Toutes les stratégies sont reçues — c'est OK (race condition avec "complete")
      return;
    }

    if (completed > 0) {
      // Résultats partiels — proposer de les utiliser ou de réessayer
      diagLog(`⚠️ Connexion interrompue après ${completed}/${total} stratégies.`, "#d29922");
      statusEl.innerHTML = `
        ⚠️ Connexion interrompue (${completed}/${total} stratégies analysées).
        <br><span style="font-size:11px; color:var(--text-muted);">
          Les résultats partiels sont disponibles, ou relance l'analyse.
        </span>`;
      statusEl.style.color = "var(--orange)";
      btn.disabled = false;
      btn.textContent = "🚀 Réessayer";

      // Sauvegarder les résultats partiels quand même
      if (Object.keys(allResults).length > 0) {
        _saveGuideCache(GuideState.symbol, GuideState.deepSearch, allResults);
        GuideState.optimizedResults = {
          symbol: GuideState.symbol, timeframe: "1d", period_years: 1.4, results: allResults,
        };
        State.optimizedParams = {};
        Object.entries(allResults).forEach(([name, d]) => { State.optimizedParams[name] = d.params; });
        setTimeout(() => renderStep(3), 1500);
      }
    } else {
      diagLog("❌ Connexion perdue. Vérifie que le serveur est démarré (debug.bat).", "#f85149");
      statusEl.innerHTML  = "❌ Connexion perdue — relance debug.bat";
      statusEl.style.color = "var(--red)";
      btn.disabled = false;
      btn.textContent = "🚀 Réessayer";
    }
  };
}

function _updateProgress(done, total) {
  const pct  = Math.round((done / total) * 100);
  const fill = document.getElementById("guide-progress-fill");
  const text = document.getElementById("guide-progress-text");
  const pctEl = document.getElementById("guide-progress-pct");
  if (fill)  fill.style.width   = pct + "%";
  if (text)  text.textContent   = `${done} / ${total} stratégies analysées`;
  if (pctEl) pctEl.textContent  = pct + "%";
}

// ─── ÉTAPE 3 — Résultats et classement ───────────────────────────────────────

function renderStep3(container) {
  if (!GuideState.optimizedResults) {
    container.innerHTML = `
      <div class="card">
        <p style="color:var(--text-secondary);">Lance d'abord l'analyse à l'étape 2.</p>
        <div class="wizard-nav">
          <button class="btn btn-primary" onclick="renderStep(2)">← Aller à l'analyse</button>
        </div>
      </div>`;
    return;
  }

  const results = GuideState.optimizedResults.results || {};
  const period  = GuideState.optimizedResults.period_years || 2.7;

  // Trier les stratégies par score décroissant
  const sorted = Object.entries(results)
    .map(([name, data]) => ({ name, ...data }))
    .sort((a, b) => (b.score || 0) - (a.score || 0));

  // Cas : aucune stratégie n'a produit assez de résultats
  if (!sorted.length) {
    container.innerHTML = `
      <div class="card">
        <div class="card-title">⚠️ Pas assez de données</div>
        <p style="color:var(--text-secondary); margin-bottom:16px;">
          L'analyse n'a pas produit assez de trades pour évaluer les stratégies.
          Cela arrive si la source de données ne dispose pas d'un historique suffisant.
          Essaie avec une paire plus liquide (BTC ou ETH) ou relance l'analyse.
        </p>
        <div class="wizard-nav">
          <button class="btn btn-secondary" onclick="renderStep(2)">← Relancer l'analyse</button>
          <button class="btn btn-primary" onclick="renderStep(4)">Passer au calcul du risque →</button>
        </div>
      </div>`;
    return;
  }

  const best = sorted[0];
  const bestInfo = STRATEGY_LABELS[best?.name] || { name: best?.name, icon: "📈", type: "" };

  // Explication de la meilleure stratégie
  const bestExplain = _explainBestStrategy(best);

  const rows = sorted.map((r, i) => {
    const m = r.metrics || {};
    const ret = m.total_return ?? 0;
    const returnColor = ret >= 0 ? "var(--green)" : "var(--red)";
    const label = STRATEGY_LABELS[r.name] || { icon: "📈", name: r.name };
    const desc  = STRATEGY_DESCRIPTIONS[r.name] || {};
    const finalCapital = (GuideState.capital * (1 + ret / 100)).toFixed(0);
    const paramStr = Object.entries(r.params || {})
      .map(([k, v]) => `<span style="background:var(--bg-primary);padding:1px 5px;border-radius:3px;font-size:10px;">${k}=${v}</span>`)
      .join(" ");

    const shColor = (m.sharpe_ratio||0) >= 1 ? "var(--green)" : (m.sharpe_ratio||0) >= 0 ? "var(--orange)" : "var(--red)";
    const ddColor = (m.max_drawdown||0) <= 15 ? "var(--green)" : (m.max_drawdown||0) <= 30 ? "var(--orange)" : "var(--red)";

    return `
      <tr class="${i === 0 ? "rank-1" : ""}" onclick="guideToggleRow('${r.name}')"
          style="cursor:pointer;" title="Cliquer pour voir l'explication complète">
        <td style="font-weight:700; color:${i === 0 ? "var(--accent)" : "inherit"}">
          ${i + 1}${i === 0 ? " 🏆" : ""}
        </td>
        <td>${label.icon} <strong>${label.name}</strong></td>
        <td style="color:${returnColor}; font-weight:700;">
          ${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%
        </td>
        <td>${m.win_rate?.toFixed(0)}%</td>
        <td style="color:${shColor}">${m.sharpe_ratio?.toFixed(2)}</td>
        <td style="color:${ddColor}">-${m.max_drawdown?.toFixed(1)}%</td>
        <td>${m.total_trades}</td>
        <td style="font-size:11px;color:var(--accent);" id="guide-chevron-${r.name}">▼</td>
      </tr>
      <tr id="guide-row-${r.name}" style="display:none;">
        <td colspan="8" style="background:rgba(88,166,255,.04); padding:16px;
            border-top:1px dashed var(--border); border-bottom:1px solid var(--border);">
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px; font-size:13px; color:var(--text-secondary); margin-bottom:12px;">
            <div>
              <div style="font-weight:600; color:var(--text-primary); margin-bottom:6px;">📖 Comment ça marche ?</div>
              <p style="line-height:1.7; margin:0;">${desc.what || "—"}</p>
            </div>
            <div>
              <div style="font-weight:600; color:var(--green); margin-bottom:4px;">✅ Fonctionne bien quand :</div>
              <p style="margin:0 0 10px; line-height:1.6;">${desc.when_works || "—"}</p>
              <div style="font-weight:600; color:var(--orange); margin-bottom:4px;">⚠️ Fonctionne moins bien quand :</div>
              <p style="margin:0; line-height:1.6;">${desc.when_fails || "—"}</p>
            </div>
          </div>
          <div style="display:flex; gap:20px; flex-wrap:wrap; align-items:center;
               background:var(--bg-elevated); border-radius:6px; padding:10px 14px; font-size:13px;">
            <div>
              💰 <span style="color:var(--text-secondary);">Si tu avais investi <strong>${GuideState.capital}€</strong> :</span>
              <strong style="color:${returnColor}; margin-left:6px;">
                → ${finalCapital}€ &nbsp;(${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%)
              </strong>
            </div>
            <div style="color:var(--text-secondary);">
              🔧 Meilleurs paramètres : ${paramStr || "—"}
            </div>
          </div>
        </td>
      </tr>`;
  }).join("");

  container.innerHTML = `
    <div class="card" style="margin-bottom:16px;">
      <div class="card-title">🏆 Meilleure stratégie : ${bestInfo.icon || ""} ${bestInfo.name || best?.name}</div>
      <p style="font-size:13px; color:var(--text-secondary); margin-bottom:12px;">
        Sur <strong>${period} ans</strong> de données de ${GuideState.symbol} :
      </p>
      <div class="grid-4" style="margin-bottom:16px;">
        ${metricCard("Rendement total",
            `${(best?.metrics?.total_return||0) >= 0 ? "+" : ""}${best?.metrics?.total_return?.toFixed(1)}%`,
            (best?.metrics?.total_return||0) >= 0 ? "var(--green)" : "var(--red)")}
        ${metricCard("Win Rate", `${best?.metrics?.win_rate?.toFixed(0)}%`,
            (best?.metrics?.win_rate||0) >= 50 ? "var(--green)" : "var(--orange)")}
        ${metricCard("Sharpe Ratio", best?.metrics?.sharpe_ratio?.toFixed(2),
            (best?.metrics?.sharpe_ratio||0) >= 1 ? "var(--green)" : "var(--orange)")}
        ${metricCard("Drawdown Max", `-${best?.metrics?.max_drawdown?.toFixed(1)}%`,
            (best?.metrics?.max_drawdown||0) <= 20 ? "var(--green)" : "var(--red)")}
      </div>
      <div style="background:var(--bg-elevated); border-radius:8px; padding:14px; font-size:13px; color:var(--text-secondary); line-height:1.7;">
        ${bestExplain}
      </div>
    </div>

    <div class="card" style="margin-bottom:16px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; flex-wrap:wrap; gap:8px;">
        <div class="card-title" style="margin-bottom:0;">📊 Classement des stratégies — ${GuideState.symbol} (${period} ans)</div>
        <button class="btn btn-secondary" onclick="guideToggleMetrics()"
                style="font-size:11px; padding:4px 10px;">
          💡 Comprendre les métriques
        </button>
      </div>

      <!-- Panneau d'explication des métriques (masqué par défaut) -->
      <div id="guide-metrics-panel" style="display:none; margin:12px 0;">
        <div style="display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:8px; font-size:12px;">
          ${[
            ["📈 Rendement", "Gain ou perte total sur la période. <strong>+10% sur 1 000€ = 1 100€</strong> au final. Positif = rentable, négatif = perte."],
            ["🎯 Win Rate", "% de trades gagnants. <strong>60% = 6 trades sur 10 sont positifs</strong>. Même avec 40%, une stratégie peut être rentable si les gains sont plus grands que les pertes."],
            ["⚡ Sharpe Ratio", "Efficacité du risque pris. <strong>> 1 = excellent</strong>, 0.5–1 = correct, < 0 = la stratégie perd. Formule : rendement ÷ volatilité."],
            ["📉 Drawdown", "Pire chute depuis un sommet. <strong>-20% = à un moment donné, tu aurais vu ton capital baisser de 20%</strong> avant de remonter. Mesure la douleur psychologique."],
            ["🔄 Trades", "Nombre d'opérations effectuées. <strong>Peu de trades</strong> = stratégie sélective (moins de frais). <strong>Beaucoup</strong> = plus d'opportunités mais aussi plus de frais."],
            ["🏆 Score", "Note globale = Sharpe × 0.5 + rendement × 0.3 − drawdown × 0.2. <strong>Un bon score combine rendement élevé ET risque maîtrisé</strong>."],
          ].map(([title, text]) => `
            <div style="background:var(--bg-elevated); border-radius:6px; padding:10px 12px; line-height:1.6;">
              <div style="font-weight:600; color:var(--text-primary); margin-bottom:4px;">${title}</div>
              <div style="color:var(--text-secondary);">${text}</div>
            </div>`).join("")}
        </div>
        <p style="font-size:11px; color:var(--text-muted); margin:8px 0 0;">
          💡 <strong>Clique sur n'importe quelle ligne</strong> du tableau pour voir l'explication de la stratégie et l'exemple concret avec ton capital.
        </p>
      </div>

      <p style="font-size:12px; color:var(--text-secondary); margin-bottom:12px;">
        Score = Sharpe×0.5 + rendement×0.3 − drawdown×0.2 &nbsp;·&nbsp;
        <em>Clique sur une ligne pour les détails ↓</em>
      </p>
      <div style="overflow-x:auto;">
        <table class="ranking-table">
          <thead>
            <tr>
              <th>#</th><th>Stratégie</th>
              <th>Rendement</th><th>Win Rate</th>
              <th>Sharpe</th><th>Drawdown</th><th>Trades</th><th></th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>

    <div id="multitf-section" style="margin:16px 0 0;"></div>

    <div class="wizard-nav">
      <button class="btn btn-secondary" onclick="renderStep(2)">← Retour</button>
      <button class="btn btn-secondary" onclick="runMultiTFAnalysis()" id="multitf-btn"
              style="display:flex; align-items:center; gap:6px;">
        📊 Tester sur différents timeframes
      </button>
      <button class="btn btn-primary" onclick="renderStep(4)">
        Calculer mon risque →
      </button>
    </div>`;

  // Si une analyse multi-TF a déjà été faite, la ré-afficher sans relancer les tests
  if (GuideState.multitfResults) {
    const results = GuideState.optimizedResults?.results || {};
    const top3 = Object.entries(results)
      .filter(([, d]) => (d.metrics?.total_trades || 0) >= 3)
      .sort((a, b) => (b[1].score || 0) - (a[1].score || 0))
      .slice(0, 3);
    setTimeout(() => {
      const btn = document.getElementById("multitf-btn");
      if (btn) btn.style.display = "none";
      renderMultiTFResults(top3, GuideState.multitfResults);
    }, 0);
  }
}

function _explainBestStrategy(best) {
  if (!best) return "Aucune stratégie n'a produit assez de trades pour être évaluée.";
  const m = best.metrics || {};
  const label = STRATEGY_LABELS[best.name] || { name: best.name, type: "" };
  const ret = m.total_return || 0;
  const wr  = m.win_rate || 0;
  const dd  = m.max_drawdown || 0;
  const sh  = m.sharpe_ratio || 0;

  let lines = [];
  lines.push(`<strong>${label.icon || "📈"} ${label.name}</strong> est de type <em>${label.type}</em>. `);

  if (ret > 50)       lines.push(`Elle aurait transformé ${GuideState.capital}€ en <strong>${(GuideState.capital * (1 + ret/100)).toFixed(0)}€</strong> (+${ret.toFixed(0)}%) sur cette période. `);
  else if (ret > 0)   lines.push(`Elle est rentable sur cette période avec +${ret.toFixed(1)}% de rendement total. `);
  else                lines.push(`Attention : elle n'est pas rentable sur cette période (${ret.toFixed(1)}%). `);

  if (wr >= 55)       lines.push(`Son taux de réussite de <strong>${wr.toFixed(0)}%</strong> est excellent (>55%) — sur 10 trades, plus de 5 sont gagnants. `);
  else if (wr >= 45)  lines.push(`Son taux de réussite de ${wr.toFixed(0)}% est correct. `);
  else                lines.push(`Son taux de réussite est de ${wr.toFixed(0)}% — elle compense par de gros gains quand elle gagne. `);

  if (dd <= 15)       lines.push(`Le drawdown maximum de <strong>${dd.toFixed(0)}%</strong> est bien maîtrisé — tu n'aurais jamais perdu plus de ${dd.toFixed(0)}% depuis un sommet. `);
  else if (dd <= 30)  lines.push(`Le drawdown de ${dd.toFixed(0)}% est acceptable mais peut être psychologiquement difficile. `);
  else                lines.push(`⚠️ Le drawdown de ${dd.toFixed(0)}% est élevé — prépare-toi à des pertes importantes temporaires. `);

  if (sh >= 1.5)      lines.push(`Le Sharpe de <strong>${sh.toFixed(2)}</strong> est excellent : le rendement est bien supérieur au risque pris. `);
  else if (sh >= 0.5) lines.push(`Le Sharpe de ${sh.toFixed(2)} est correct. `);

  lines.push(`<br><br><em>Note : Ces résultats sont historiques. Les performances passées ne garantissent pas les performances futures.</em>`);
  return lines.join("");
}

function guideToggleRow(name) {
  const row     = document.getElementById(`guide-row-${name}`);
  const chevron = document.getElementById(`guide-chevron-${name}`);
  if (!row) return;
  const isOpen = row.style.display !== "none";

  // Fermer toutes les autres lignes
  Object.keys(STRATEGY_LABELS).forEach(k => {
    const r = document.getElementById(`guide-row-${k}`);
    const c = document.getElementById(`guide-chevron-${k}`);
    if (r) r.style.display = "none";
    if (c) c.textContent = "▼";
  });

  // Ouvrir/fermer la ligne cliquée
  if (!isOpen) {
    row.style.display = "table-row";
    if (chevron) chevron.textContent = "▲";
  }
}

function guideToggleMetrics() {
  const panel = document.getElementById("guide-metrics-panel");
  if (!panel) return;
  panel.style.display = panel.style.display === "none" ? "block" : "none";
}

// ─── ÉTAPE 4 — Calculer le risque ────────────────────────────────────────────

function renderStep4(container) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">Étape 4 — Mon capital et mon niveau de risque</div>
      <p style="color:var(--text-secondary); margin-bottom:20px; font-size:13px;">
        La gestion du risque est <strong>la règle numéro 1</strong> du trading.
        On ne risque jamais plus de 1-2% de son capital par trade.
        Si tu perds 10 trades d'affilée, tu ne perds que 10-20% au total — pas tout ton capital.
      </p>

      <div class="capital-slider-block">
        <label style="font-weight:600;">Mon capital de départ</label>
        <input type="range" id="guide-capital-slider"
               min="100" max="10000" step="100" value="${GuideState.capital}"
               oninput="updateCapitalDisplay(this.value)">
        <div style="display:flex; justify-content:space-between; font-size:11px; color:var(--text-muted);">
          <span>100€</span><span>10 000€</span>
        </div>
      </div>

      <div class="capital-display">
        <div class="cap-item">
          <div class="cap-label">Capital de départ</div>
          <div class="cap-value" id="guide-cap-total">${GuideState.capital}€</div>
        </div>
        <div class="cap-item">
          <div class="cap-label">Risque max par trade (2%)</div>
          <div class="cap-value" id="guide-cap-risk">${(GuideState.capital * 0.02).toFixed(0)}€</div>
        </div>
        <div class="cap-item">
          <div class="cap-label">Perte max sur 10 trades perdants</div>
          <div class="cap-value" id="guide-cap-max-loss" style="color:var(--red);">
            -${(GuideState.capital * 0.02 * 10).toFixed(0)}€
          </div>
        </div>
        <div class="cap-item">
          <div class="cap-label">Capital restant après 10 pertes</div>
          <div class="cap-value" id="guide-cap-remaining">
            ${(GuideState.capital * 0.8).toFixed(0)}€
          </div>
        </div>
      </div>

      <div style="background:rgba(88,166,255,.05); border:1px solid var(--accent); border-radius:8px; padding:14px; margin-top:16px; font-size:13px;">
        💡 <strong>La règle des 2%</strong> : ne jamais risquer plus de 2% de son capital par trade.
        Avec un stop-loss de 3%, ta taille de position sera de
        <strong id="guide-position-size">${(GuideState.capital * 0.02 / 0.03).toFixed(0)}€</strong>
        maximum (2% ÷ 3% stop = ~67% du capital engagé, mais seulement 2% vraiment en risque).
      </div>

      <div class="wizard-nav">
        <button class="btn btn-secondary" onclick="renderStep(3)">← Retour</button>
        <button class="btn btn-primary" onclick="renderStep(5)">
          Lancer le Combo Optimal →
        </button>
      </div>
    </div>`;
}

function updateCapitalDisplay(val) {
  GuideState.capital = parseFloat(val);
  const risk = GuideState.capital * 0.02;
  const maxLoss = risk * 10;
  const remaining = GuideState.capital - maxLoss;
  const posSize = (risk / 0.03).toFixed(0);

  document.getElementById("guide-cap-total").textContent = `${GuideState.capital}€`;
  document.getElementById("guide-cap-risk").textContent  = `${risk.toFixed(0)}€`;
  document.getElementById("guide-cap-max-loss").textContent = `-${maxLoss.toFixed(0)}€`;
  document.getElementById("guide-cap-remaining").textContent = `${Math.max(0, remaining).toFixed(0)}€`;
  document.getElementById("guide-position-size").textContent = `${posSize}€`;
}

// ─── ÉTAPE 5 — Combo Pondéré sur les Meilleures Stratégies ──────────────────

function renderStep5(container) {
  const results = GuideState.optimizedResults?.results || {};
  if (!Object.keys(results).length) {
    container.innerHTML = `
      <div class="card">
        <p style="color:var(--text-secondary);">Lance d'abord l'analyse à l'étape 2.</p>
        <div class="wizard-nav">
          <button class="btn btn-primary" onclick="renderStep(2)">← Aller à l'analyse</button>
        </div>
      </div>`;
    return;
  }

  // Initialiser la sélection au premier passage
  if (!GuideState.comboSelection) {
    const { selected } = _buildSmartCombo(results);
    GuideState.comboSelection = new Set(selected.map(r => r.name));
  }

  _renderComboBuilder(container, results);
}

// ─── Helpers Combo Builder ────────────────────────────────────────────────────

/**
 * Sélectionne automatiquement les stratégies à inclure dans le combo :
 * celles avec un score positif (rentables et bien risquées).
 * Garantit au minimum 2 stratégies (les meilleures si tout est négatif).
 */
function _buildSmartCombo(results) {
  const sorted = Object.entries(results)
    .map(([name, data]) => ({ name, ...data }))
    .sort((a, b) => (b.score || 0) - (a.score || 0));

  const eligible = sorted.filter(r => (r.score || 0) > 0);
  const selected = eligible.length >= 2 ? eligible : sorted.slice(0, Math.min(3, sorted.length));
  const excluded = sorted.filter(r => !selected.find(s => s.name === r.name));
  return { selected, excluded, all: sorted };
}

/**
 * Calcule les poids normalisés à partir des scores.
 * Un score plus élevé = un poids plus fort dans le vote.
 * Si tous les scores sont négatifs, répartition égale.
 */
function _calcWeights(selection, results) {
  const weights = {};
  let totalPositive = 0;

  selection.forEach(name => {
    const score = Math.max(results[name]?.score || 0, 0);
    weights[name] = score;
    totalPositive += score;
  });

  const n = selection.size;
  selection.forEach(name => {
    weights[name] = totalPositive > 0
      ? weights[name] / totalPositive
      : 1 / n;
  });
  return weights;
}

/** Construit l'interface combo builder et l'injecte dans container. */
function _renderComboBuilder(container, results) {
  const weights   = _calcWeights(GuideState.comboSelection, results);
  const sorted    = Object.entries(results)
    .map(([name, data]) => ({ name, ...data }))
    .sort((a, b) => (b.score || 0) - (a.score || 0));

  const selected = sorted.filter(r => GuideState.comboSelection.has(r.name));
  const excluded = sorted.filter(r => !GuideState.comboSelection.has(r.name));
  const n = selected.length;
  const cPct = Math.round(GuideState.consensusLevel * 100);

  // Cartes stratégies incluses
  const selectedCards = selected.map(r => {
    const label = STRATEGY_LABELS[r.name] || { icon: "📈", name: r.name };
    const w     = weights[r.name] || 0;
    const wPct  = Math.round(w * 100);
    const ret   = r.metrics?.total_return ?? 0;
    const retColor = ret >= 0 ? "var(--green)" : "var(--red)";
    return `
      <div onclick="guideToggleStrategy('${r.name}')" title="Cliquer pour exclure"
           style="cursor:pointer; padding:12px 14px; border-radius:8px;
                  border:2px solid var(--green); background:rgba(63,185,80,.05);
                  transition:opacity .15s;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:6px;">
          <div>
            <span style="font-weight:700;">${label.icon} ${label.name}</span>
            <span style="color:${retColor}; font-size:13px; margin-left:8px; font-weight:600;">
              ${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%
            </span>
          </div>
          <div style="text-align:right; flex-shrink:0; margin-left:8px;">
            <div style="font-size:11px; color:var(--text-secondary);">Poids</div>
            <div style="font-size:16px; font-weight:800; color:var(--accent);">${wPct}%</div>
          </div>
        </div>
        <div style="background:var(--border); border-radius:3px; height:5px; overflow:hidden; margin-bottom:6px;">
          <div style="height:100%; width:${wPct}%; background:var(--accent); border-radius:3px; transition:width .4s;"></div>
        </div>
        <div style="font-size:11px; color:var(--text-muted);">
          Score : ${(r.score||0).toFixed(2)} · Sharpe : ${(r.metrics?.sharpe_ratio||0).toFixed(2)} · ${r.metrics?.total_trades||0} trades
          &nbsp;·&nbsp;<em style="color:var(--red);">✕ exclure</em>
        </div>
      </div>`;
  }).join("");

  // Cartes stratégies exclues
  const excludedCards = excluded.map(r => {
    const label = STRATEGY_LABELS[r.name] || { icon: "📈", name: r.name };
    const ret   = r.metrics?.total_return ?? 0;
    const retColor = ret >= 0 ? "var(--green)" : "var(--red)";
    const reason = (r.score||0) <= 0
      ? `Score négatif (${(r.score||0).toFixed(2)}) — peu performante sur cette période`
      : `Retirée manuellement`;
    return `
      <div onclick="guideToggleStrategy('${r.name}')" title="Cliquer pour inclure"
           style="cursor:pointer; padding:10px 14px; border-radius:8px;
                  border:1px dashed var(--border); opacity:0.65;
                  display:flex; justify-content:space-between; align-items:center; gap:8px;
                  transition:opacity .15s;">
        <div>
          <span style="font-weight:600; color:var(--text-muted);">${label.icon} ${label.name}</span>
          <span style="color:${retColor}; font-size:12px; margin-left:8px;">${ret >= 0 ? "+" : ""}${ret?.toFixed(1)}%</span>
          <div style="font-size:11px; color:var(--text-muted); margin-top:2px;">${reason}</div>
        </div>
        <div style="font-size:12px; color:var(--accent); white-space:nowrap; flex-shrink:0;">+ Inclure</div>
      </div>`;
  }).join("");

  // Explications du consensus selon le niveau choisi
  const consensusExplain = [
    [0.25, "Agressif",   "var(--orange)", "Un seul signal suffit presque. Plus de trades, plus de risque."],
    [0.40, "Équilibré",  "var(--accent)",  "Bon compromis : les stratégies dominantes doivent s'accorder. Recommandé pour débuter."],
    [0.55, "Prudent",    "var(--green)",   "Consensus fort requis. Peu de trades mais très sélectif — idéal si tu n'as pas le temps de surveiller."],
  ];

  container.innerHTML = `
    <!-- Explication du principe -->
    <div style="background:rgba(88,166,255,.05); border:1px solid var(--accent); border-radius:8px; padding:14px; margin-bottom:16px; font-size:13px;">
      <strong>💡 Le Combo pondéré</strong> — chaque stratégie "vote" proportionnellement à ses performances.
      Les meilleures ont plus de poids. Un signal n'est généré que si des stratégies représentant
      au moins <strong>${cPct}% du poids total</strong> sont d'accord.
      C'est plus robuste qu'une seule stratégie et évite les faux signaux.
    </div>

    <!-- Stratégies incluses -->
    <div class="card" style="margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <div class="card-title" style="margin:0;">✅ Incluses dans le combo (${n})</div>
        <span style="font-size:12px; color:var(--text-muted);">Cliquer pour exclure</span>
      </div>
      <div style="display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:8px;">
        ${selectedCards || '<p style="color:var(--text-muted);">Aucune stratégie sélectionnée.</p>'}
      </div>
    </div>

    <!-- Stratégies exclues -->
    ${excluded.length > 0 ? `
    <div class="card" style="margin-bottom:12px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <div class="card-title" style="margin:0; color:var(--text-muted);">⛔ Exclues (${excluded.length})</div>
        <span style="font-size:12px; color:var(--text-muted);">Cliquer pour réintégrer</span>
      </div>
      <div style="display:flex; flex-direction:column; gap:6px;">
        ${excludedCards}
      </div>
    </div>` : ""}

    <!-- Niveau de consensus -->
    <div class="card" style="margin-bottom:12px;">
      <div class="card-title">⚖️ Niveau de consensus requis</div>
      <p style="font-size:13px; color:var(--text-secondary); margin-bottom:12px;">
        À quel point les stratégies doivent-elles être d'accord avant d'agir ?
      </p>
      <div style="display:flex; gap:8px; margin-bottom:12px; flex-wrap:wrap;">
        ${consensusExplain.map(([val, lbl, col, desc]) => `
          <div onclick="guideSetConsensus(${val})"
               style="flex:1; min-width:140px; cursor:pointer; padding:12px; border-radius:8px; text-align:center;
                      border:2px solid ${Math.abs(GuideState.consensusLevel - val) < 0.01 ? col : 'var(--border)'};
                      background:${Math.abs(GuideState.consensusLevel - val) < 0.01 ? 'rgba(88,166,255,.06)' : 'transparent'};
                      transition:all .15s;">
            <div style="font-weight:700; font-size:13px; margin-bottom:2px;">${lbl}</div>
            <div style="font-size:22px; font-weight:800; color:${col};">${Math.round(val*100)}%</div>
            <div style="font-size:11px; color:var(--text-muted); margin-top:4px; line-height:1.4;">${desc}</div>
          </div>`).join("")}
      </div>
      <div style="font-size:12px; color:var(--text-muted); background:var(--bg-elevated); border-radius:6px; padding:10px; line-height:1.6;">
        Avec <strong>${n} stratégies</strong> et un consensus de <strong>${cPct}%</strong> :
        un signal se déclenche quand les stratégies qui votent dans le même sens cumulent
        au moins ${cPct}% du poids total.
        La stratégie la plus lourde pèse <strong>${Math.round(Math.max(...Object.values(weights)) * 100)}%</strong>
        — elle ne peut pas décider seule.
      </div>
    </div>

    <div id="guide-combo-status" style="display:none;"></div>
    <div id="guide-combo-results"></div>

    <div class="wizard-nav">
      <button class="btn btn-secondary" onclick="renderStep(4)">← Retour</button>
      <button class="btn btn-primary" id="guide-combo-btn" onclick="runGuideCombo()"
              ${n < 2 ? "disabled" : ""}>
        ▶ Lancer le Combo (${n} stratégies · ${cPct}% consensus)
      </button>
    </div>`;
}

function guideToggleStrategy(name) {
  if (!GuideState.comboSelection) return;
  if (GuideState.comboSelection.has(name)) {
    if (GuideState.comboSelection.size <= 2) return; // minimum 2 stratégies
    GuideState.comboSelection.delete(name);
  } else {
    GuideState.comboSelection.add(name);
  }
  renderStep(5); // Re-render (comboSelection est préservé car déjà != null)
}

function guideSetConsensus(val) {
  GuideState.consensusLevel = val;
  renderStep(5);
}

async function runGuideCombo() {
  const btn       = document.getElementById("guide-combo-btn");
  const statusEl  = document.getElementById("guide-combo-status");
  const resultsEl = document.getElementById("guide-combo-results");

  btn.disabled = true;
  btn.textContent = "⏳ Backtest en cours…";
  statusEl.style.display = "block";
  statusEl.innerHTML = `<div class="card"><div class="loading"><div class="spinner"></div> Backtest du combo en cours…</div></div>`;

  const optimized  = GuideState.optimizedResults?.results || {};

  // Utiliser uniquement les stratégies sélectionnées avec leurs poids calculés
  const strategies = [...(GuideState.comboSelection || new Set(Object.keys(optimized)))];
  const weights    = _calcWeights(new Set(strategies), optimized);

  const paramsPerStrategy = {};
  strategies.forEach(k => { paramsPerStrategy[k] = optimized[k]?.params || {}; });

  try {
    const result = await api("/api/backtest/combo", {
      method: "POST",
      body: JSON.stringify({
        symbol:               GuideState.symbol,
        timeframe:            "1d",
        limit:                500,
        strategies:           strategies,
        weights:              weights,           // poids proportionnels aux scores
        consensus:            GuideState.consensusLevel,
        params_per_strategy:  paramsPerStrategy,
        initial_capital:      GuideState.capital,
        risk_per_trade:       2.0,
        stop_loss_pct:        3.0,
        take_profit_pct:      6.0,
      }),
    });

    GuideState.comboResults = result;
    statusEl.style.display = "none";
    renderGuideComboResults(result, resultsEl, strategies, weights);

  } catch (e) {
    statusEl.innerHTML = `<div class="card"><p style="color:var(--red)">Erreur : ${e.message}</p></div>`;
    btn.disabled = false;
    btn.textContent = "▶ Réessayer";
  }
}

function renderGuideComboResults(results, container, strategies, weights) {
  const m = results.metrics || {};
  const ret = m.total_return || 0;
  const isPositive = ret >= 0;
  const finalCapital = GuideState.capital * (1 + ret / 100);
  const optimized = GuideState.optimizedResults?.results || {};
  const cPct = Math.round(GuideState.consensusLevel * 100);

  // Résumé de la composition du combo
  const compoHtml = (strategies || []).map(name => {
    const label = STRATEGY_LABELS[name] || { icon: "📈", name };
    const w = weights ? Math.round((weights[name] || 0) * 100) : 0;
    const r = optimized[name]?.metrics?.total_return ?? 0;
    return `
      <div style="display:flex; align-items:center; gap:8px; padding:4px 0;">
        <span style="width:20px;">${label.icon}</span>
        <span style="flex:1; font-size:12px;">${label.name}</span>
        <div style="width:80px; background:var(--border); border-radius:3px; height:6px; overflow:hidden;">
          <div style="height:100%; width:${w}%; background:var(--accent); border-radius:3px;"></div>
        </div>
        <span style="width:32px; text-align:right; font-size:12px; font-weight:700; color:var(--accent);">${w}%</span>
        <span style="width:40px; text-align:right; font-size:11px; color:${r>=0?"var(--green)":"var(--red)"};">
          ${r>=0?"+":""}${r?.toFixed(0)}%
        </span>
      </div>`;
  }).join("");

  container.innerHTML = `
    <div class="card" style="margin-bottom:16px;">
      <div class="card-title">🎯 Résultats du Combo Personnalisé — ${GuideState.symbol}</div>

      <!-- Composition du combo -->
      <div style="background:var(--bg-elevated); border-radius:8px; padding:12px 14px; margin-bottom:16px;">
        <div style="font-size:11px; color:var(--text-muted); margin-bottom:8px; display:flex; justify-content:space-between;">
          <span>COMPOSITION DU COMBO (${strategies?.length || 0} stratégies)</span>
          <span>Consensus requis : <strong>${cPct}%</strong></span>
        </div>
        ${compoHtml}
      </div>

      <div class="grid-4" style="margin-bottom:16px;">
        ${metricCard("Rendement", `${isPositive?"+":""}${ret.toFixed(1)}%`,
            isPositive?"var(--green)":"var(--red)")}
        ${metricCard("Win Rate", `${m.win_rate?.toFixed(0)}%`,
            (m.win_rate||0)>=50?"var(--green)":"var(--orange)")}
        ${metricCard("Sharpe Ratio", m.sharpe_ratio?.toFixed(2),
            (m.sharpe_ratio||0)>=1?"var(--green)":"var(--orange)")}
        ${metricCard("Drawdown Max", `-${m.max_drawdown?.toFixed(1)}%`,
            (m.max_drawdown||0)<=20?"var(--green)":"var(--red)")}
      </div>
      <div style="display:flex; gap:24px; align-items:center; flex-wrap:wrap;">
        <div>
          <div style="font-size:12px;color:var(--text-secondary);">Capital initial</div>
          <div style="font-size:22px;font-weight:700;">${GuideState.capital.toFixed(0)}€</div>
        </div>
        <div style="font-size:24px;color:var(--text-muted);">→</div>
        <div>
          <div style="font-size:12px;color:var(--text-secondary);">Capital final estimé</div>
          <div style="font-size:22px;font-weight:700;color:${isPositive?"var(--green)":"var(--red)"}">
            ${finalCapital.toFixed(0)}€
          </div>
        </div>
        <div style="padding:10px 18px;background:${isPositive?"rgba(63,185,80,.1)":"rgba(248,81,73,.1)"};border-radius:8px;">
          <span style="font-size:18px;font-weight:800;color:${isPositive?"var(--green)":"var(--red)"}">
            ${isPositive?"+":""}${ret.toFixed(1)}%
          </span>
        </div>
      </div>
    </div>

    <div class="card" style="background:rgba(88,166,255,.05); border:1px solid var(--accent); margin-bottom:16px;">
      <div class="card-title">🎓 Et maintenant ?</div>
      <p style="font-size:13px; color:var(--text-secondary); line-height:1.8;">
        Ces résultats sont <strong>historiques sur ~1.4 ans de données</strong>.
        Avant d'investir de l'argent réel, explore les options avancées :<br><br>
        • <strong>Strategy Lab</strong> : ajuste manuellement les paramètres de chaque stratégie<br>
        • <strong>Backtester</strong> : teste différentes périodes (1 mois, 1 an, 3 ans)<br>
        • <strong>Gestionnaire de Risque</strong> : calcule exactement ta taille de position<br><br>
        ⚠️ Les performances passées ne garantissent pas les performances futures.
        Commence toujours en mode <em>paper trading</em> (simulation) avant le réel.
      </p>
      <div style="margin-top:16px; display:flex; gap:12px; flex-wrap:wrap;">
        <button class="btn btn-secondary" onclick="navigate('lab')" style="font-size:12px;">
          🔬 Strategy Lab
        </button>
        <button class="btn btn-secondary" onclick="navigate('backtest')" style="font-size:12px;">
          ⏪ Backtester
        </button>
        <button class="btn btn-secondary" onclick="renderStep(5)" style="font-size:12px;">
          🔧 Modifier le combo
        </button>
      </div>
    </div>`;

  const btn = document.getElementById("guide-combo-btn");
  if (btn) {
    btn.disabled = false;
    btn.textContent = "🔄 Recommencer depuis le début";
    btn.onclick = () => { GuideState.comboSelection = null; renderStep(1); };
  }
}


// ─── Analyse Multi-Timeframe ───────────────────────────────────────────────────

/**
 * Lance 6 backtests en parallèle (top 3 stratégies × 1h + 4h)
 * et combine avec les résultats 1d déjà calculés à l'étape 2.
 */
async function runMultiTFAnalysis() {
  const results = GuideState.optimizedResults?.results || {};

  // Sélectionner les 3 meilleures stratégies avec au moins 3 trades
  const top3 = Object.entries(results)
    .filter(([, d]) => (d.metrics?.total_trades || 0) >= 3)
    .sort((a, b) => (b[1].score || 0) - (a[1].score || 0))
    .slice(0, 3);

  if (!top3.length) {
    alert("Pas assez de stratégies avec des résultats pour comparer les timeframes.");
    return;
  }

  // Cacher le bouton d'activation
  const btn = document.getElementById("multitf-btn");
  if (btn) btn.style.display = "none";

  const section = document.getElementById("multitf-section");
  const total = top3.length * 2;  // 2 nouveaux timeframes (1h, 4h)

  section.innerHTML = `
    <div style="background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:16px;">
      <div style="font-weight:600; margin-bottom:10px; color:var(--text-primary);">
        📊 Analyse multi-timeframe en cours…
      </div>
      <div style="font-size:12px; color:var(--text-secondary); margin-bottom:8px;">
        Test des <strong>${top3.length} meilleures stratégies</strong> sur 1h et 4h
        (les résultats 1j sont déjà connus)
      </div>
      <div class="multitf-bar-bg">
        <div class="multitf-bar" id="multitf-bar" style="width:0%"></div>
      </div>
      <div style="font-size:12px; color:var(--text-secondary);">
        <span id="multitf-done">0</span>/${total} tests terminés…
      </div>
    </div>`;

  // Matrice résultats : données 1d déjà connues depuis l'étape 2
  const matrix = {};
  for (const [name, data] of top3) {
    matrix[name] = { "1d": data.metrics };
  }

  const TIMEFRAMES = [
    { tf: "1h", limit: 720 },   // ~30 jours
    { tf: "4h", limit: 500 },   // ~83 jours
  ];

  let done = 0;
  const updateProgress = () => {
    done++;
    const el = document.getElementById("multitf-done");
    const bar = document.getElementById("multitf-bar");
    if (el) el.textContent = done;
    if (bar) bar.style.width = `${Math.round(done / total * 100)}%`;
  };

  const promises = top3.flatMap(([name, data]) =>
    TIMEFRAMES.map(({ tf, limit }) =>
      api("/api/backtest", {
        method: "POST",
        body: JSON.stringify({
          symbol:          GuideState.symbol,
          timeframe:       tf,
          limit,
          strategy:        name,
          params:          data.params || {},
          initial_capital: GuideState.capital,
          risk_per_trade:  2,
          stop_loss_pct:   3,
          take_profit_pct: 6,
        }),
      })
      .then(res => { updateProgress(); return { name, tf, metrics: res.metrics }; })
      .catch(() => { updateProgress(); return { name, tf, metrics: null }; })
    )
  );

  const allResults = await Promise.all(promises);
  for (const { name, tf, metrics } of allResults) {
    if (matrix[name]) matrix[name][tf] = metrics;
  }

  GuideState.multitfResults = matrix;
  renderMultiTFResults(top3, matrix);
}

/**
 * Affiche le tableau heatmap multi-timeframe + recommandation pédagogique.
 */
function renderMultiTFResults(top3, matrix) {
  const section = document.getElementById("multitf-section");
  if (!section) return;

  const TF_COLS = [
    { tf: "1h", label: "1h (30 jours)",  desc: "Trading actif" },
    { tf: "4h", label: "4h (3 mois)",    desc: "Équilibré" },
    { tf: "1d", label: "1j (1.4 an)",    desc: "Swing" },
  ];

  // ── Calculer le score composite de chaque cellule ──
  const cellScore = (m) => {
    if (!m || (m.total_trades || 0) < 3) return -Infinity;
    return (m.sharpe_ratio || 0) * 0.5
         + ((m.total_return || 0) / 100) * 0.3
         - ((m.max_drawdown || 0) / 100) * 0.2;
  };

  // Trouver la meilleure cellule (strategy, timeframe)
  let bestScore = -Infinity;
  let bestStrategy = null;
  let bestTF = null;

  for (const [name] of top3) {
    for (const { tf } of TF_COLS) {
      const s = cellScore(matrix[name]?.[tf]);
      if (s > bestScore) {
        bestScore = s;
        bestStrategy = name;
        bestTF = tf;
      }
    }
  }

  // ── Construire les lignes du tableau ──
  const rows = top3.map(([name]) => {
    const label = STRATEGY_LABELS[name] || { icon: "📈", name };
    const cells = TF_COLS.map(({ tf }) => {
      const m = matrix[name]?.[tf];
      const isBest = name === bestStrategy && tf === bestTF;
      return _multitfCell(m, isBest);
    });

    // Colonne "Best TF" pour cette stratégie
    let bestTFForRow = "—";
    let bestScoreForRow = -Infinity;
    for (const { tf, label: tfLabel } of TF_COLS) {
      const s = cellScore(matrix[name]?.[tf]);
      if (s > bestScoreForRow) {
        bestScoreForRow = s;
        bestTFForRow = tf.toUpperCase();
      }
    }

    return `<tr>
      <td>${label.icon || ""} ${label.name || name}</td>
      ${cells.join("")}
      <td style="font-weight:600; color:var(--accent); font-size:12px;">${bestScoreForRow > -Infinity ? bestTFForRow : "—"}</td>
    </tr>`;
  }).join("");

  // ── Texte de recommandation ──
  const recommendation = _multitfRecommendationText(bestStrategy, bestTF,
    matrix[bestStrategy]?.[bestTF]);

  const bestLabel = STRATEGY_LABELS[bestStrategy] || { icon: "📈", name: bestStrategy };
  const bestTFLabels = { "1h": "1h", "4h": "4h", "1d": "1j" };

  section.innerHTML = `
    <div style="background:var(--bg-card); border:1px solid var(--border); border-radius:10px; padding:16px; margin-top:4px;">
      <div style="font-weight:700; font-size:14px; margin-bottom:12px; color:var(--text-primary);">
        📊 Résultats Multi-Timeframe — ${GuideState.symbol}
      </div>

      <div style="overflow-x:auto;">
        <table class="multitf-table">
          <thead>
            <tr>
              <th style="text-align:left;">Stratégie</th>
              ${TF_COLS.map(c => `<th>${c.label}<br><span style="font-size:10px;opacity:.6;">${c.desc}</span></th>`).join("")}
              <th>Meilleur TF</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>

      <div style="background:var(--bg-elevated); border-radius:8px; padding:12px 14px; margin-top:12px; line-height:1.7;">
        ${recommendation}
      </div>

      ${bestStrategy && bestTF ? `
      <div style="margin-top:12px; display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn btn-primary" onclick="useMultiTFConfig('${bestStrategy}', '${bestTF}')">
          ✅ Utiliser ${bestLabel.icon || ""} ${bestLabel.name} sur ${bestTFLabels[bestTF]} →
        </button>
        <button class="btn btn-secondary" onclick="runMultiTFAnalysis()" style="font-size:12px;">
          🔄 Relancer
        </button>
      </div>` : ""}
    </div>`;
}

/**
 * Génère le HTML d'une cellule du tableau multi-TF.
 */
function _multitfCell(m, isBest) {
  if (!m || (m.total_trades || 0) < 3) {
    return `<td><span class="multitf-cell multitf-neutral">—</span></td>`;
  }
  const ret = m.total_return || 0;
  const wr  = m.win_rate || 0;
  const trades = m.total_trades || 0;
  const colorClass = ret >= 0 ? "multitf-positive" : "multitf-negative";
  const bestClass = isBest ? " multitf-best" : "";
  const sign = ret >= 0 ? "+" : "";

  return `<td>
    <span class="multitf-cell ${colorClass}${bestClass}">
      <strong>${sign}${ret.toFixed(1)}%</strong>
      ${isBest ? '<span class="multitf-best-badge">⭐</span>' : ""}
      <br><span style="font-size:10px; opacity:.7;">${trades} trades · ${wr.toFixed(0)}% WR</span>
    </span>
  </td>`;
}

/**
 * Génère le texte pédagogique de recommandation.
 */
function _multitfRecommendationText(bestStrategy, bestTF, metrics) {
  if (!bestStrategy || !metrics) {
    return "Aucune combinaison ne ressort clairement. Essaie avec d'autres stratégies ou timeframes.";
  }

  const label = STRATEGY_LABELS[bestStrategy] || { icon: "📈", name: bestStrategy };
  const ret    = (metrics.total_return || 0).toFixed(1);
  const wr     = (metrics.win_rate || 0).toFixed(0);
  const trades = metrics.total_trades || 0;
  const dd     = (metrics.max_drawdown || 0).toFixed(1);

  const tfDescriptions = {
    "1h": {
      name:  "1 heure",
      freq:  `${trades} trades en 30 jours (${(trades / 4).toFixed(0)} par semaine)`,
      style: "Day trading : nécessite de suivre le marché plusieurs fois par jour.",
      tip:   "Adapté si tu peux regarder les marchés régulièrement.",
    },
    "4h": {
      name:  "4 heures",
      freq:  `${trades} trades en 3 mois (${(trades / 13).toFixed(0)} par semaine)`,
      style: "Swing trading court : vérification 1-2 fois par jour suffisant.",
      tip:   "Idéal pour débuter : bon équilibre activité / sérénité.",
    },
    "1d": {
      name:  "journalier",
      freq:  `${trades} trades en 1.4 an (${(trades / 17).toFixed(0)} par mois)`,
      style: "Swing trading long : une vérification par jour maximum.",
      tip:   "Le plus tranquille : peu de trades mais plus de réflexion par trade.",
    },
  };

  const tf = tfDescriptions[bestTF] || tfDescriptions["1d"];

  return `<strong>🏆 Recommandation : ${label.icon || ""} ${label.name} sur ${tf.name}</strong><br>
    <span style="color:var(--green);">+${ret > 0 ? ret : "?"} %</span> de rendement ·
    <strong>${trades}</strong> trades · Win rate <strong>${wr}%</strong> ·
    Drawdown max <span style="color:var(--red);">${dd}%</span><br>
    <br>
    <span style="color:var(--text-secondary);">${tf.freq}. ${tf.style}</span><br>
    <span style="color:var(--accent); font-size:12px;">💡 ${tf.tip}</span>`;
}

/**
 * Applique la config recommandée (stratégie + timeframe) et continue vers étape 4.
 */
function useMultiTFConfig(strategy, timeframe) {
  GuideState.selectedStrategy  = strategy;
  GuideState.selectedTimeframe = timeframe;
  // Pré-sélectionner cette stratégie seule dans le combo (étape 5)
  GuideState.comboSelection = new Set([strategy]);
  renderStep(4);
}

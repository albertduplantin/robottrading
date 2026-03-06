/**
 * app.js — Application principale
 * Gère la navigation entre les pages et l'état global.
 */

// ─── État global ─────────────────────────────────────────────────────────────

const State = {
  currentPage: "watchlist",
  symbol: "BTC/USDT",
  timeframe: "1h",
  strategy: "rsi",
  strategyParams: {},
  strategies: {},      // Chargé depuis l'API
  ws: null,            // WebSocket pour les prix live
  optimizedParams: {}, // Résultats de /api/optimize/all (wizard)
};

// ─── Navigation ──────────────────────────────────────────────────────────────

function navigate(page) {
  // Masquer toutes les pages
  document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
  document.querySelectorAll(".nav-subitem").forEach(n => n.classList.remove("active"));

  // Afficher la page cible
  const pageEl   = document.getElementById(`page-${page}`);
  const navEl    = document.querySelector(`.nav-item[data-page="${page}"]`);
  const subNavEl = document.querySelector(`.nav-subitem[data-page="${page}"]`);
  if (pageEl)   pageEl.classList.add("active");
  if (navEl)    navEl.classList.add("active");
  if (subNavEl) subNavEl.classList.add("active");

  State.currentPage = page;

  // Déclencher le chargement de la page
  if (page === "watchlist") initWatchlistPage();
  if (page === "dashboard") loadDashboard();
  if (page === "lab")       loadStrategyLab();
  if (page === "backtest")  initBacktestPage();
  if (page === "risk")      initRiskPage();
  if (page === "guide")     initGuidePage();
  if (page === "paper")     initPaperPage();
}

function toggleAvance(e) {
  e.stopPropagation();
  const navEl  = document.getElementById("nav-avance");
  const menu   = document.getElementById("nav-avance-submenu");
  const isOpen = menu.classList.toggle("open");
  navEl.classList.toggle("open", isOpen);
}

// ─── API Helper ──────────────────────────────────────────────────────────────

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(err.detail || "Erreur serveur");
  }
  return response.json();
}

function showError(container, message) {
  container.innerHTML = `
    <div style="padding:20px; color: var(--red); background: rgba(248,81,73,.1);
                border-radius:8px; border:1px solid var(--red);">
      ⚠️ ${message}
    </div>`;
}

function showLoading(container) {
  container.innerHTML = `
    <div class="loading">
      <div class="spinner"></div>
      Chargement…
    </div>`;
}

// ─── WebSocket Prix ──────────────────────────────────────────────────────────

function connectWebSocket() {
  if (State.ws) State.ws.close();

  const wsUrl = `ws://${location.host}/ws/prices?symbol=${encodeURIComponent(State.symbol)}`;
  State.ws = new WebSocket(wsUrl);

  State.ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "ticker") updateTickerBar(msg.data);
  };

  State.ws.onclose = () => {
    // Reconnexion automatique après 5 secondes
    setTimeout(connectWebSocket, 5000);
  };
}

function updateTickerBar(data) {
  const priceEl  = document.getElementById("ticker-price");
  const changeEl = document.getElementById("ticker-change");
  const highEl   = document.getElementById("ticker-high");
  const lowEl    = document.getElementById("ticker-low");
  const volEl    = document.getElementById("ticker-volume");

  if (!priceEl) return;

  const isPositive = data.change_24h >= 0;
  priceEl.textContent = formatPrice(data.price);
  changeEl.textContent = `${isPositive ? "+" : ""}${data.change_24h?.toFixed(2)}%`;
  changeEl.className = `ticker-change ${isPositive ? "positive" : "negative"}`;
  if (highEl) highEl.textContent = formatPrice(data.high_24h);
  if (lowEl)  lowEl.textContent  = formatPrice(data.low_24h);
  if (volEl)  volEl.textContent  = formatVolume(data.volume_24h);
}

// ─── Formatage ───────────────────────────────────────────────────────────────

function formatPrice(price) {
  if (!price) return "—";
  if (price > 1000) return price.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (price > 1)    return price.toFixed(4);
  return price.toFixed(6);
}

function formatVolume(vol) {
  if (!vol) return "—";
  if (vol > 1e9) return (vol / 1e9).toFixed(2) + "B";
  if (vol > 1e6) return (vol / 1e6).toFixed(2) + "M";
  if (vol > 1e3) return (vol / 1e3).toFixed(2) + "K";
  return vol.toFixed(2);
}

function formatDate(ts) {
  // ts peut être en secondes ou en ms
  const d = new Date(ts > 1e10 ? ts : ts * 1000);
  return d.toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit", year: "2-digit" });
}

// ─── Initialisation ──────────────────────────────────────────────────────────

async function init() {
  // Charger les stratégies disponibles
  try {
    State.strategies = await api("/api/strategies");
  } catch (e) {
    console.error("Impossible de charger les stratégies:", e);
  }

  // Écouter les clics de navigation (nav-item avec data-page)
  document.querySelectorAll(".nav-item[data-page]").forEach(item => {
    item.addEventListener("click", () => navigate(item.dataset.page));
  });
  // Écouter les clics sur les sous-items "Avancé"
  document.querySelectorAll(".nav-subitem[data-page]").forEach(item => {
    item.addEventListener("click", () => navigate(item.dataset.page));
  });

  // Connecter le WebSocket
  connectWebSocket();

  // Statut serveur : vérification immédiate puis toutes les 20s
  _checkServerStatus();
  setInterval(_checkServerStatus, 20_000);

  // Naviguer vers la page par défaut
  navigate("watchlist");
}

async function _checkServerStatus() {
  const dot   = document.getElementById("server-status-dot");
  const label = document.getElementById("server-status-label");
  if (!dot || !label) return;
  try {
    const r = await fetch("/api/strategies", { signal: AbortSignal.timeout(4000) });
    if (r.ok) {
      dot.className   = "status-dot live";
      label.textContent = "Serveur actif";
      label.style.color = "var(--green)";
    } else {
      throw new Error("non-ok");
    }
  } catch {
    dot.className   = "status-dot offline";
    label.textContent = "Serveur hors ligne";
    label.style.color = "var(--red)";
  }
}

document.addEventListener("DOMContentLoaded", init);

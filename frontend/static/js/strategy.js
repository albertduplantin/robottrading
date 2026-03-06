/**
 * strategy.js — Strategy Lab
 * Interface interactive pour explorer et ajuster les stratégies.
 * Les sliders recalculent les indicateurs en temps réel.
 */

let labChart = null;
let labData = null;
let labDebounceTimer = null;

async function loadStrategyLab() {
  renderStrategySelector();
  await loadLabData();
}

/**
 * Affiche les cartes de sélection de stratégie.
 */
function renderStrategySelector() {
  const container = document.getElementById("strategy-selector");
  if (!container) return;

  const badges = {
    rsi:          { text: "Mean Reversion",   cls: "badge-mean-reversion" },
    ma_crossover: { text: "Trend Following",  cls: "badge-trend-following" },
    macd:         { text: "Momentum",         cls: "badge-trend-following" },
    bollinger:    { text: "Mean Reversion",   cls: "badge-mean-reversion" },
    stoch_rsi:    { text: "Mean Reversion+",  cls: "badge-mean-reversion" },
    supertrend:   { text: "Trend Following",  cls: "badge-trend-following" },
    adx:          { text: "Filtre Tendance",  cls: "badge-trend-following" },
    combo:        { text: "Combo Vote",       cls: "badge-combo" },
  };

  container.innerHTML = Object.entries(State.strategies).map(([key, strat]) => {
    const badge = badges[key] || { text: key, cls: "" };
    return `
      <div class="strategy-card ${State.strategy === key ? "active" : ""}"
           onclick="selectStrategy('${key}')">
        <span class="strategy-card-badge ${badge.cls}">${badge.text}</span>
        <div class="strategy-card-name">${strat.name}</div>
        <div class="strategy-card-desc">${strat.description}</div>
      </div>`;
  }).join("");
}

/**
 * Sélectionne une stratégie et recharge les sliders.
 */
function selectStrategy(key) {
  State.strategy = key;
  State.strategyParams = {};
  renderStrategySelector();
  renderParams();
  renderLongDescription();
  onParamsChange();
}

/**
 * Affiche l'explication longue de la stratégie sélectionnée.
 */
function renderLongDescription() {
  const container = document.getElementById("strategy-long-desc");
  if (!container) return;

  const strat = State.strategies[State.strategy];
  if (!strat?.long_description) { container.style.display = "none"; return; }

  // Convertir le markdown simplifié en HTML
  const html = strat.long_description
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\n/g, "<br>");

  container.innerHTML = html;
  container.style.display = "block";
  container.classList.add("expanded");
}

/**
 * Génère dynamiquement les sliders selon les paramètres de la stratégie.
 */
function renderParams() {
  const container = document.getElementById("params-container");
  if (!container) return;

  const strat = State.strategies[State.strategy];
  if (!strat) { container.innerHTML = "<p>Sélectionne une stratégie.</p>"; return; }

  // Initialiser les valeurs par défaut
  strat.param_definitions.forEach(p => {
    if (State.strategyParams[p.name] === undefined) {
      State.strategyParams[p.name] = p.default;
    }
  });

  container.innerHTML = strat.param_definitions.map(p => {
    if (p.type === "select") {
      // Sélecteur (SMA / EMA)
      return `
        <div class="param-group">
          <div class="param-label">
            <span class="param-name">${p.label}</span>
            ${p.description ? `<span class="tooltip" data-tip="${p.description.replace(/"/g, '&quot;')}">?</span>` : ""}
          </div>
          <select onchange="onSelectChange('${p.name}', this.value)">
            ${p.options.map(opt =>
              `<option value="${opt}" ${State.strategyParams[p.name] === opt ? "selected" : ""}>${opt}</option>`
            ).join("")}
          </select>
        </div>`;
    }

    // Slider
    const val = State.strategyParams[p.name] ?? p.default;
    return `
      <div class="param-group">
        <div class="param-label">
          <span class="param-name">${p.label}</span>
          <span class="param-value" id="val-${p.name}">${val}</span>
          ${p.description ? `<span class="tooltip" data-tip="${p.description.replace(/"/g, '&quot;')}">?</span>` : ""}
        </div>
        <input type="range"
               id="slider-${p.name}"
               min="${p.min}" max="${p.max}" step="${p.step}" value="${val}"
               oninput="onSliderInput('${p.name}', this.value)">
      </div>`;
  }).join("");
}

/**
 * Appelé quand un slider bouge.
 */
function onSliderInput(name, value) {
  const numVal = parseFloat(value);
  State.strategyParams[name] = numVal;

  // Mettre à jour l'affichage de la valeur
  const el = document.getElementById(`val-${name}`);
  if (el) el.textContent = numVal;

  // Debounce : attendre 400ms d'inactivité avant de recalculer
  clearTimeout(labDebounceTimer);
  labDebounceTimer = setTimeout(onParamsChange, 400);
}

function onSelectChange(name, value) {
  State.strategyParams[name] = value;
  clearTimeout(labDebounceTimer);
  labDebounceTimer = setTimeout(onParamsChange, 200);
}

/**
 * Chargement initial des données de prix pour le lab.
 */
async function loadLabData() {
  const container = document.getElementById("lab-chart-container");
  if (!container) return;

  showLoading(document.getElementById("lab-signal") || document.createElement("div"));

  try {
    const priceData = await api(
      `/api/prices/${encodeURIComponent(State.symbol)}?timeframe=${State.timeframe}&limit=200`
    );
    labData = priceData;

    // Initialiser le graphique du lab
    if (!labChart) {
      initMainChart("lab-chart-container", "lab-rsi-container");
      labChart = mainChart;
    }

    updateChart(priceData.candles, {});
    renderParams();
    renderLongDescription();
    await onParamsChange();
  } catch (e) {
    showError(container, e.message);
  }
}

/**
 * Recalcule les indicateurs et le signal avec les paramètres actuels.
 * Appelé à chaque changement de slider.
 */
async function onParamsChange() {
  const signalContainer = document.getElementById("lab-signal");
  if (signalContainer) {
    signalContainer.innerHTML = `<div class="loading"><div class="spinner"></div>Calcul…</div>`;
  }

  try {
    const result = await api("/api/indicators", {
      method: "POST",
      body: JSON.stringify({
        symbol: State.symbol,
        timeframe: State.timeframe,
        limit: 200,
        strategy: State.strategy,
        params: State.strategyParams,
      }),
    });

    // Mettre à jour le graphique avec les nouveaux indicateurs
    if (labData) {
      const overbought = State.strategyParams["overbought"] || 70;
      const oversold   = State.strategyParams["oversold"]   || 30;
      updateChart(labData.candles, result.indicators, overbought, oversold);
    }

    // Afficher le signal
    if (signalContainer) {
      renderSignal(result.signal, signalContainer);
    }

  } catch (e) {
    if (signalContainer) showError(signalContainer, e.message);
  }
}

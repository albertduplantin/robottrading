"""
Calcul des indicateurs techniques.

Un indicateur technique est un calcul mathématique appliqué au prix
pour aider à prédire la direction future du marché.

Chaque fonction prend une liste de prix (close) et retourne
une liste de valeurs calculées (avec None aux positions insuffisantes).
"""
import numpy as np
import pandas as pd


def sma(prices: list[float], period: int) -> list[float | None]:
    """
    SMA = Simple Moving Average (Moyenne Mobile Simple)

    Fait la moyenne des 'period' derniers prix.
    Exemple avec period=3 : SMA = (prix-2 + prix-1 + prix) / 3

    Utilité : Lisser le bruit du marché et voir la tendance.
    Plus la période est longue, plus la moyenne est "lente" et lisse.
    """
    s = pd.Series(prices)
    result = s.rolling(window=period).mean()
    return [None if pd.isna(v) else round(float(v), 6) for v in result]


def ema(prices: list[float], period: int) -> list[float | None]:
    """
    EMA = Exponential Moving Average (Moyenne Mobile Exponentielle)

    Similaire à la SMA mais donne plus de poids aux prix récents.
    Réagit donc plus vite aux changements de tendance que la SMA.

    Utilité : Identifier les tendances tout en restant réactif.
    """
    s = pd.Series(prices)
    result = s.ewm(span=period, adjust=False).mean()
    return [None if pd.isna(v) else round(float(v), 6) for v in result]


def rsi(prices: list[float], period: int = 14) -> list[float | None]:
    """
    RSI = Relative Strength Index (Indice de Force Relative)

    Mesure la vitesse et l'ampleur des mouvements de prix.
    Valeur entre 0 et 100.

    Interprétation classique :
    - RSI > 70 → marché "suracheté" → possible retournement à la baisse
    - RSI < 30 → marché "survendu"  → possible rebond à la hausse
    - RSI = 50 → neutre

    Formule : RSI = 100 - (100 / (1 + RS))
    où RS = moyenne des hausses / moyenne des baisses sur 'period' jours
    """
    s = pd.Series(prices)
    delta = s.diff()

    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = gains.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / period, adjust=False).mean()

    rs = avg_gain / avg_loss
    rsi_values = 100 - (100 / (1 + rs))

    # Les 'period' premières valeurs ne sont pas fiables
    rsi_values.iloc[:period] = None

    return [None if pd.isna(v) else round(float(v), 2) for v in rsi_values]


def macd(prices: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> dict:
    """
    MACD = Moving Average Convergence Divergence

    Mesure la relation entre deux EMA (rapide et lente).
    Composé de 3 lignes :
    - Ligne MACD     : EMA(fast) - EMA(slow)
    - Ligne Signal   : EMA(9) de la ligne MACD
    - Histogramme    : MACD - Signal

    Signaux classiques :
    - MACD croise Signal vers le haut → signal d'achat
    - MACD croise Signal vers le bas  → signal de vente
    - Histogramme positif → momentum haussier
    - Histogramme négatif → momentum baissier
    """
    s = pd.Series(prices)
    ema_fast = s.ewm(span=fast, adjust=False).mean()
    ema_slow = s.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line

    def clean(series):
        return [None if pd.isna(v) else round(float(v), 6) for v in series]

    return {
        "macd": clean(macd_line),
        "signal": clean(signal_line),
        "histogram": clean(histogram),
    }


def bollinger_bands(prices: list[float], period: int = 20, std_dev: float = 2.0) -> dict:
    """
    Bandes de Bollinger

    Enveloppe autour d'une SMA basée sur l'écart-type (volatilité).
    - Bande supérieure : SMA + (std_dev × écart-type)
    - Bande centrale  : SMA
    - Bande inférieure: SMA - (std_dev × écart-type)

    Interprétation :
    - Prix proche de la bande supérieure → marché tendu, possible retournement
    - Prix proche de la bande inférieure → marché survendu, possible rebond
    - Bandes serrées → faible volatilité, mouvement fort à venir
    - Bandes larges  → forte volatilité
    """
    s = pd.Series(prices)
    middle = s.rolling(window=period).mean()
    std = s.rolling(window=period).std()
    upper = middle + (std_dev * std)
    lower = middle - (std_dev * std)

    def clean(series):
        return [None if pd.isna(v) else round(float(v), 6) for v in series]

    return {
        "upper": clean(upper),
        "middle": clean(middle),
        "lower": clean(lower),
    }


def stochastic_rsi(prices: list[float], rsi_period: int = 14, stoch_period: int = 14,
                   smooth_k: int = 3, smooth_d: int = 3) -> dict:
    """
    Stochastic RSI — Combinaison du RSI et de l'oscillateur Stochastique.

    Alors que le RSI mesure la vitesse des prix, le StochRSI mesure
    la position du RSI par rapport à sa propre plage historique.
    Résultat : indicateur plus sensible que le RSI seul.

    Valeurs entre 0 et 100 (ou 0 et 1 dans certaines implémentations).
    - %K > 80 → suracheté (potentielle vente)
    - %K < 20 → survendu (potentiel achat)
    - %K croise %D vers le haut → signal d'achat
    - %K croise %D vers le bas  → signal de vente

    Paramètres optimaux (consensus académique) :
    rsi_period=14, stoch_period=14, smooth_k=3, smooth_d=3
    """
    s = pd.Series(prices)

    # Calculer le RSI
    delta = s.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = gains.ewm(alpha=1 / rsi_period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1 / rsi_period, adjust=False).mean()
    rs = avg_gain / avg_loss
    rsi_series = 100 - (100 / (1 + rs))
    rsi_series.iloc[:rsi_period] = float("nan")

    # Appliquer le stochastique sur le RSI
    rsi_min = rsi_series.rolling(window=stoch_period).min()
    rsi_max = rsi_series.rolling(window=stoch_period).max()
    stoch_rsi_raw = (rsi_series - rsi_min) / (rsi_max - rsi_min + 1e-10) * 100

    # Lissage : %K et %D
    k = stoch_rsi_raw.rolling(window=smooth_k).mean()
    d = k.rolling(window=smooth_d).mean()

    def clean(series):
        return [None if pd.isna(v) else round(float(v), 2) for v in series]

    return {"k": clean(k), "d": clean(d)}


def atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> list[float | None]:
    """
    ATR = Average True Range (Plage Vraie Moyenne)

    Mesure la volatilité du marché sur 'period' bougies.
    Plus l'ATR est élevé, plus le marché est volatil (grosses bougies).

    True Range = max(
        High - Low,            ← amplitude de la bougie
        |High - Close(prev)|,  ← gap haussier
        |Low - Close(prev)|    ← gap baissier
    )
    ATR = moyenne mobile exponentielle du True Range

    Utilisé par : Supertrend, position sizing, stop-loss adaptatif.
    Paramètre optimal : 14 périodes (consensus universel).
    """
    high = pd.Series(highs)
    low = pd.Series(lows)
    close = pd.Series(closes)

    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)

    atr_series = tr.ewm(alpha=1 / period, adjust=False).mean()
    return [None if pd.isna(v) else round(float(v), 6) for v in atr_series]


def supertrend(highs: list[float], lows: list[float], closes: list[float],
               period: int = 10, multiplier: float = 3.0) -> dict:
    """
    Supertrend — Indicateur de tendance basé sur l'ATR.

    Dessine une ligne de support/résistance dynamique :
    - Prix AU-DESSUS de la ligne Supertrend → tendance HAUSSIÈRE
    - Prix EN-DESSOUS de la ligne Supertrend → tendance BAISSIÈRE
    - Changement de direction → signal d'entrée

    Calcul :
    - Bande haute = (H+L)/2 + multiplier × ATR
    - Bande basse  = (H+L)/2 - multiplier × ATR
    - La ligne suit la tendance en s'ajustant pour ne jamais repartir en arrière

    Paramètres optimaux (Zerodha, TradingView, backtests crypto) :
    period=10, multiplier=3.0 (meilleur équilibre signal/bruit sur crypto 1h-4h)
    Pour daily : period=7, multiplier=3.0
    """
    n = len(closes)
    if n < period + 1:
        return {"supertrend": [None] * n, "direction": [None] * n}

    atr_values = atr(highs, lows, closes, period)
    hl2 = [(h + l) / 2 for h, l in zip(highs, lows)]

    st = [None] * n
    direction = [None] * n  # 1 = haussier, -1 = baissier

    upper_band = [None] * n
    lower_band = [None] * n

    for i in range(n):
        if atr_values[i] is None:
            continue
        upper_band[i] = hl2[i] + multiplier * atr_values[i]
        lower_band[i] = hl2[i] - multiplier * atr_values[i]

    for i in range(period, n):
        if lower_band[i] is None:
            continue

        # Ajuster les bandes (ne jamais revenir en arrière)
        if lower_band[i - 1] is not None:
            lower_band[i] = max(lower_band[i], lower_band[i - 1]) if closes[i - 1] > lower_band[i - 1] else lower_band[i]
        if upper_band[i - 1] is not None:
            upper_band[i] = min(upper_band[i], upper_band[i - 1]) if closes[i - 1] < upper_band[i - 1] else upper_band[i]

        # Déterminer la direction
        prev_dir = direction[i - 1] if direction[i - 1] is not None else 1
        if closes[i] > (st[i - 1] or upper_band[i]):
            direction[i] = 1
            st[i] = lower_band[i]
        elif closes[i] < (st[i - 1] or lower_band[i]):
            direction[i] = -1
            st[i] = upper_band[i]
        else:
            direction[i] = prev_dir
            st[i] = lower_band[i] if prev_dir == 1 else upper_band[i]

    return {
        "supertrend": [round(v, 6) if v is not None else None for v in st],
        "direction": direction,
    }


def adx(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> dict:
    """
    ADX = Average Directional Index (Indice Directionnel Moyen)

    Mesure la FORCE de la tendance (pas sa direction !).
    Composé de 3 lignes :
    - ADX      : force de la tendance (0-100)
    - DI+      : force de la tendance haussière
    - DI-      : force de la tendance baissière

    Interprétation :
    - ADX < 20 : pas de tendance claire (éviter les stratégies de tendance)
    - ADX 20-25 : tendance faible qui se forme
    - ADX 25-50 : tendance forte → entrer dans le sens de DI+ vs DI-
    - ADX > 50 : tendance très forte (rare, souvent en fin de mouvement)
    - DI+ > DI- ET ADX > 25 → signal HAUSSIER fort
    - DI- > DI+ ET ADX > 25 → signal BAISSIER fort

    Paramètre optimal : 14 (standard Wilder original)
    """
    high = pd.Series(highs)
    low = pd.Series(lows)
    close = pd.Series(closes)

    prev_high = high.shift(1)
    prev_low = low.shift(1)
    prev_close = close.shift(1)

    # True Range
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)

    # Directional Movement
    up_move = high - prev_high
    down_move = prev_low - low

    dm_plus = pd.Series([
        up if (up > down and up > 0) else 0
        for up, down in zip(up_move, down_move)
    ], index=high.index)

    dm_minus = pd.Series([
        down if (down > up and down > 0) else 0
        for up, down in zip(up_move, down_move)
    ], index=high.index)

    # Smooth with Wilder's method (EMA with alpha=1/period)
    atr_smooth = tr.ewm(alpha=1 / period, adjust=False).mean()
    di_plus_raw = dm_plus.ewm(alpha=1 / period, adjust=False).mean()
    di_minus_raw = dm_minus.ewm(alpha=1 / period, adjust=False).mean()

    di_plus = 100 * di_plus_raw / atr_smooth
    di_minus = 100 * di_minus_raw / atr_smooth

    dx = 100 * (di_plus - di_minus).abs() / (di_plus + di_minus + 1e-10)
    adx_line = dx.ewm(alpha=1 / period, adjust=False).mean()

    # Les premières valeurs ne sont pas fiables
    adx_line.iloc[:period * 2] = float("nan")
    di_plus.iloc[:period] = float("nan")
    di_minus.iloc[:period] = float("nan")

    def clean(s):
        return [None if pd.isna(v) else round(float(v), 2) for v in s]

    return {
        "adx": clean(adx_line),
        "di_plus": clean(di_plus),
        "di_minus": clean(di_minus),
    }


def ichimoku(highs: list[float], lows: list[float], closes: list[float],
             tenkan_period: int = 9, kijun_period: int = 26, senkou_b_period: int = 52) -> dict:
    """
    Ichimoku Kinko Hyo (nuage d'Ichimoku)

    Système d'analyse complet à 5 composantes créé par Goichi Hosoda (1969).
    "Ichimoku Kinko Hyo" = "Équilibre du marché en un coup d'œil" en japonais.
    Publié après 30 ans de recherche.

    Composantes :
    - Tenkan-sen  : (max_9 + min_9) / 2  — ligne de conversion, tendance courte
    - Kijun-sen   : (max_26 + min_26) / 2 — ligne de base, tendance longue
    - Senkou A    : (Tenkan + Kijun) / 2, décalé 26 bougies en avant
    - Senkou B    : (max_52 + min_52) / 2, décalé 26 bougies en avant
    - Le nuage (Kumo) : zone entre Senkou A et Senkou B

    Signaux :
    - TK Cross haussier + prix au-dessus du nuage → BUY fort
    - TK Cross baissier + prix en-dessous du nuage → SELL fort
    - Prix dans le nuage → indécision

    Pour le backtesting sans lookahead bias : Senkou A et B sont décalés
    avec .shift(kijun_period) ce qui donne la valeur cloud vue au moment t.

    Paramètres d'origine (Hosoda) : 9, 26, 52 (calendrier japonais 6j/semaine)
    Adaptation crypto 24h/7j : 10, 30, 60 (certains traders)
    """
    high = pd.Series(highs)
    low = pd.Series(lows)
    close = pd.Series(closes)

    def donchian_mid(period):
        return (high.rolling(period).max() + low.rolling(period).min()) / 2

    tenkan = donchian_mid(tenkan_period)
    kijun = donchian_mid(kijun_period)

    # Senkou A et B : valeur projetée depuis kijun_period bougies en arrière
    # (shift forward = la valeur calculée à i-kijun_period apparaît à i → cloud actuel)
    senkou_a = ((tenkan + kijun) / 2).shift(kijun_period)
    senkou_b = donchian_mid(senkou_b_period).shift(kijun_period)

    # Prix d'il y a kijun_period bougies (pour la comparaison Chikou)
    close_26_ago = close.shift(kijun_period)

    def clean(series):
        return [None if pd.isna(v) else round(float(v), 6) for v in series]

    return {
        "tenkan": clean(tenkan),
        "kijun": clean(kijun),
        "senkou_a": clean(senkou_a),
        "senkou_b": clean(senkou_b),
        "close_26_ago": clean(close_26_ago),
    }


def vwap_zscore(highs: list[float], lows: list[float], closes: list[float],
                volumes: list[float], period: int = 20) -> dict:
    """
    VWAP (Volume Weighted Average Price) avec bandes de déviation Z-Score.

    Le VWAP = prix moyen pondéré par le volume.
    C'est le niveau de référence des traders institutionnels (hedge funds, market makers).

    VWAP = Σ(prix_typique × volume) / Σ(volume)
    où prix_typique = (High + Low + Close) / 3

    Z-Score = (prix - VWAP) / écart-type de la déviation
    → Mesure statistiquement combien d'écarts-types le prix s'éloigne du VWAP.

    Interprétation :
    - Z > +2 → prix statistiquement trop haut → vendre (anomalie positive)
    - Z < -2 → prix statistiquement trop bas  → acheter (anomalie négative)
    - Z ∈ [-1, +1] → prix "normal" → attendre

    En théorie des probabilités (distribution normale) :
    95.4% des valeurs sont dans la plage [-2σ, +2σ]
    → Un Z-score > 2 est un événement rare → retour à la normale probable.

    Paramètre optimal : period=20 (4 semaines en daily, standard institutionnel)
    """
    high = pd.Series(highs)
    low = pd.Series(lows)
    close = pd.Series(closes)
    volume = pd.Series(volumes)

    # Prix typique = (H + L + C) / 3
    typical_price = (high + low + close) / 3

    # VWAP roulant = somme(tp × vol) / somme(vol) sur la fenêtre
    tp_vol = typical_price * volume
    vwap = tp_vol.rolling(window=period).sum() / volume.rolling(window=period).sum()

    # Écart-type des résidus (prix - VWAP) sur la même fenêtre
    residuals = typical_price - vwap
    std = residuals.rolling(window=period).std()

    # Z-score
    zscore = residuals / (std + 1e-10)

    # Bandes de déviation ±1σ et ±2σ
    upper_2 = vwap + 2 * std
    lower_2 = vwap - 2 * std
    upper_1 = vwap + 1 * std
    lower_1 = vwap - 1 * std

    def clean(series):
        return [None if pd.isna(v) else round(float(v), 4) for v in series]

    return {
        "vwap": clean(vwap),
        "zscore": clean(zscore),
        "upper_2": clean(upper_2),
        "lower_2": clean(lower_2),
        "upper_1": clean(upper_1),
        "lower_1": clean(lower_1),
    }


def linear_regression_channel(closes: list[float], period: int = 50,
                               num_std: float = 2.0) -> dict:
    """
    Canal de Régression Linéaire (Linear Regression Channel — OLS)

    Applique la régression par moindres carrés (Ordinary Least Squares) sur
    une fenêtre glissante pour tracer la tendance "pure" des prix.

    Fondement mathématique :
    Pour une fenêtre de N prix, on minimise Σ(y_réel - y_prédit)²
    - Pente a = Σ[(x-x̄)(y-ȳ)] / Σ(x-x̄)²
    - Canal supérieur/inférieur = droite ± num_std × écart-type des résidus

    R² (coefficient de détermination) = 1 - Σ(résidus²) / Σ(y-ȳ)²
    → Mesure la qualité de la tendance : 1.0 = parfait, 0.0 = aucune tendance

    Signaux :
    - Prix rebondit de la bande inférieure → ACHETER (retour vers la médiane)
    - Prix rebondit de la bande supérieure → VENDRE  (retour vers la médiane)
    - R² faible → pas de tendance → signaux ignorés

    Paramètre optimal : period=50 (2 mois daily), num_std=2.0

    Implémentation : entièrement vectorisée (numpy matriciel) — pas de boucle Python.
    Toutes les fenêtres glissantes sont calculées simultanément via sliding_window_view,
    ce qui libère le GIL numpy et évite de bloquer l'event loop asyncio.
    """
    n = len(closes)
    close_arr = np.array(closes, dtype=float)

    if n < period:
        empty = [None] * n
        return {"midline": empty, "upper": empty, "lower": empty, "slope": empty, "r2": empty}

    # ── Toutes les fenêtres glissantes en une seule vue mémoire (sans copie) ──
    # windows shape : (n - period + 1, period) — opération O(1)
    windows = np.lib.stride_tricks.sliding_window_view(close_arr, window_shape=period)
    m = windows.shape[0]  # nombre de fenêtres valides

    # ── Vecteur x partagé par toutes les fenêtres ──
    x = np.arange(period, dtype=float)
    x_mean = x.mean()           # = (period - 1) / 2
    x_c = x - x_mean            # x centré, shape (period,)
    ss_xx = np.dot(x_c, x_c)    # scalaire

    # ── Moyennes y par fenêtre : shape (m,) ──
    y_mean = windows.mean(axis=1)

    # ── y centré : shape (m, period) ──
    y_c = windows - y_mean[:, np.newaxis]

    # ── Pente OLS vectorisée : a = (y_c · x_c) / ss_xx → shape (m,) ──
    a = y_c.dot(x_c) / ss_xx

    # ── Ordonnée à l'origine : b = y_mean - a * x_mean → shape (m,) ──
    b = y_mean - a * x_mean

    # ── Valeur prédite au DERNIER point de chaque fenêtre → shape (m,) ──
    pred_last = a * (period - 1) + b

    # ── Résidus sur toute la fenêtre : shape (m, period) ──
    y_pred_all = a[:, np.newaxis] * x[np.newaxis, :] + b[:, np.newaxis]
    residuals = windows - y_pred_all

    # ── Écart-type des résidus (ddof=2 = 2 paramètres estimés) → shape (m,) ──
    # OLS residuals ont une moyenne nulle par construction → std = sqrt(ss_res / dof)
    dof = max(period - 2, 1)
    ss_res = np.einsum("ij,ij->i", residuals, residuals)   # somme des carrés rapide
    std_err = np.sqrt(ss_res / dof)

    # ── R² : 1 - ss_res / ss_tot → shape (m,) ──
    ss_tot = np.einsum("ij,ij->i", y_c, y_c)
    r2 = np.clip(1.0 - ss_res / (ss_tot + 1e-10), 0.0, 1.0)

    # ── Construction du résultat avec padding None pour les period-1 premières positions ──
    pad = [None] * (period - 1)

    def _to_list(arr, ndigits):
        return pad + [round(float(v), ndigits) for v in arr]

    return {
        "midline": _to_list(pred_last, 6),
        "upper":   _to_list(pred_last + num_std * std_err, 6),
        "lower":   _to_list(pred_last - num_std * std_err, 6),
        "slope":   _to_list(a, 8),
        "r2":      _to_list(r2, 4),
    }


def compute_all(closes: list[float], params: dict = None) -> dict:
    """
    Calcule tous les indicateurs en une fois avec les paramètres donnés.
    Utilisé par le Strategy Lab pour mettre à jour le graphique en temps réel.
    """
    p = params or {}
    return {
        "sma_fast": sma(closes, p.get("sma_fast_period", 20)),
        "sma_slow": sma(closes, p.get("sma_slow_period", 50)),
        "ema_fast": ema(closes, p.get("ema_fast_period", 20)),
        "ema_slow": ema(closes, p.get("ema_slow_period", 50)),
        "rsi": rsi(closes, p.get("rsi_period", 14)),
        "macd": macd(closes),
        "bollinger": bollinger_bands(closes, p.get("bb_period", 20), p.get("bb_std", 2.0)),
    }

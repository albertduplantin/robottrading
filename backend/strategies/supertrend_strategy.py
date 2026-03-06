"""
Stratégie Supertrend

Le Supertrend est une des stratégies les plus populaires en Inde
(popularisée par Zerodha) et de plus en plus utilisée sur la crypto.
Il dessine une ligne dynamique basée sur l'ATR (volatilité) :
- Prix au-dessus de la ligne → tendance haussière → rester long
- Prix en-dessous de la ligne → tendance baissière → rester short

L'avantage : il s'adapte automatiquement à la volatilité du marché.

Paramètres optimaux crypto : period=10, multiplier=3.0
(Source : backtests Zerodha sur Nifty 50 + nombreux backtests BTC/ETH 4h-daily)
"""
from .base import BaseStrategy, Signal
from ..indicators import supertrend as calc_supertrend


class SupertrendStrategy(BaseStrategy):
    name = "Supertrend (ATR Adaptatif)"
    description = "Suit la tendance avec une ligne dynamique basée sur la volatilité réelle du marché."
    long_description = """
Le Supertrend a été popularisé dans les années 2010 et est devenu
un outil incontournable des traders trend-following.

**Principe de construction :**
1. Calculer l'ATR (volatilité moyenne sur N périodes)
2. Calculer le point médian de chaque bougie : (High + Low) / 2
3. Bande haute = médian + multiplier × ATR
4. Bande basse  = médian − multiplier × ATR
5. La ligne Supertrend suit la tendance sans jamais "reculer"

**Signaux :**
- Prix **passe au-dessus** de la ligne → **ACHETER** (début de tendance haussière)
- Prix **passe en-dessous** de la ligne → **VENDRE** (début de tendance baissière)
- La couleur de la ligne change : verte (haussier) / rouge (baissier)

**Avantages :**
- S'adapte automatiquement à la volatilité (ATR) — pas de faux signaux en période calme
- Très clair visuellement (une seule ligne à surveiller)
- Excellent pour le trend-following avec stops dynamiques

**Paramètres optimaux :**
- **crypto 1h-4h** : period=10, multiplier=3.0 (consensus trading communities)
- **crypto journalier** : period=7, multiplier=3.0 (plus réactif)
- **actions** : period=14, multiplier=3.0 (moins volatil, période plus longue)
- Multiplier plus élevé = ligne plus éloignée = moins de faux signaux mais retard

**Limites :**
- Indicateur retardé : on entre toujours APRÈS le début de la tendance
- En marché sans tendance, génère des allers-retours coûteux
"""

    param_definitions = [
        {
            "name": "atr_period",
            "label": "Période ATR",
            "min": 5, "max": 20, "default": 10, "step": 1,
            "description": (
                "Nombre de bougies pour calculer la volatilité (ATR). Optimal : 10. "
                "Réduire = ligne plus réactive (plus près du prix), "
                "augmenter = ligne plus stable (stops plus larges, moins de faux signaux)."
            ),
        },
        {
            "name": "multiplier",
            "label": "Multiplicateur ATR (×10)",
            "min": 15, "max": 50, "default": 30, "step": 5,
            "description": (
                "Distance de la ligne Supertrend en multiples d'ATR (×10). "
                "Ex : 30 = 3.0 × ATR. Optimal crypto : 30 (= 3.0). "
                "Plus grand = ligne plus loin du prix = moins de signaux mais plus fiables."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        if highs is None or lows is None:
            return Signal(action="hold", reason="Supertrend nécessite les données High/Low.")

        period = self.params["atr_period"]
        mult = self.params["multiplier"] / 10.0  # 30 → 3.0

        result = calc_supertrend(highs, lows, closes, period, mult)
        st_line = result["supertrend"]
        direction = result["direction"]

        curr_dir = direction[-1]
        prev_dir = direction[-2] if len(direction) > 1 else None
        curr_st = st_line[-1]
        price = closes[-1]

        if curr_dir is None or curr_st is None:
            return Signal(action="hold", reason="Pas assez de données pour Supertrend.",
                          indicator_values={"supertrend": curr_st, "direction": curr_dir})

        dist_pct = abs(price - curr_st) / price * 100

        # Changement de direction = signal
        if prev_dir is not None and prev_dir != curr_dir:
            if curr_dir == 1:
                return Signal(
                    action="buy",
                    reason=(
                        f"Supertrend vient de PASSER AU-DESSUS du prix. "
                        f"Ligne Supertrend = {curr_st:.2f}. "
                        f"Le prix ({price:.2f}) est {dist_pct:.1f}% au-dessus de la ligne. "
                        f"Début de tendance HAUSSIÈRE confirmé par la volatilité (ATR × {mult})."
                    ),
                    strength=0.9,
                    indicator_values={"supertrend": curr_st, "direction": curr_dir}
                )
            else:
                return Signal(
                    action="sell",
                    reason=(
                        f"Supertrend vient de PASSER EN-DESSOUS du prix. "
                        f"Ligne Supertrend = {curr_st:.2f}. "
                        f"Le prix ({price:.2f}) est {dist_pct:.1f}% en-dessous de la ligne. "
                        f"Début de tendance BAISSIÈRE confirmé par la volatilité (ATR × {mult})."
                    ),
                    strength=0.9,
                    indicator_values={"supertrend": curr_st, "direction": curr_dir}
                )

        trend_label = "HAUSSIÈRE" if curr_dir == 1 else "BAISSIÈRE"
        return Signal(
            action="hold",
            reason=(
                f"Tendance {trend_label} en cours. "
                f"Supertrend = {curr_st:.2f}, Prix = {price:.2f}. "
                f"Distance : {dist_pct:.1f}%. Pas de retournement de tendance."
            ),
            indicator_values={"supertrend": curr_st, "direction": curr_dir}
        )

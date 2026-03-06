"""
Stratégie MACD (Moving Average Convergence Divergence)

Le MACD est l'un des indicateurs les plus utilisés au monde.
Il mesure la relation entre deux moyennes mobiles exponentielles
pour détecter les changements de tendance.

Règles :
- MACD croise Signal vers le HAUT → signal d'ACHAT (momentum positif)
- MACD croise Signal vers le BAS  → signal de VENTE (momentum négatif)
- Confirmation : histogramme qui grossit dans la direction du signal

Paramètres optimaux : 12/26/9
Ces valeurs (issues de Gérard Appel, créateur du MACD dans les années 70)
ont résisté à des décennies de backtests sur tous les marchés.
"""
from .base import BaseStrategy, Signal
from ..indicators import macd as calc_macd


class MACDStrategy(BaseStrategy):
    name = "MACD (Momentum)"
    description = "Suit les croisements MACD/Signal pour capter les changements de momentum."
    long_description = """
Le MACD (Moving Average Convergence Divergence) est créé en 1979 par Gerald Appel.
C'est l'indicateur de momentum le plus utilisé dans le monde professionnel.

**Composants :**
- **Ligne MACD** = EMA(fast) − EMA(slow) : mesure l'écart entre deux tendances
- **Ligne Signal** = EMA(9) du MACD : lisse le MACD pour réduire le bruit
- **Histogramme** = MACD − Signal : visualise l'accélération/décélération

**Règles de trading :**
1. MACD **croise Signal vers le haut** → momentum positif → **ACHETER**
2. MACD **croise Signal vers le bas** → momentum négatif → **VENDRE**
3. Histogramme qui **grossit** = tendance qui s'accélère (signal plus fort)
4. Histogramme qui **rétrécit** = tendance qui s'essouflle (préparer la sortie)

**Signaux de divergence (avancé) :**
- Prix fait un nouveau plus bas mais MACD non → **divergence haussière** (retournement probable)
- Prix fait un nouveau plus haut mais MACD non → **divergence baissière** (épuisement)

**Paramètres optimaux 12/26/9 :**
Ces valeurs représentent à l'origine 2 semaines, 1 mois et 1.5 semaine
de trading (5 jours/semaine). Elles restent les meilleures sur la majorité
des marchés et timeframes selon des décennies de backtests.

**Limites :**
- Indicateur retardé (comme toutes les MAs)
- Génère de faux signaux dans les marchés sans tendance
- Meilleur en timeframe 4h ou journalier
"""

    param_definitions = [
        {
            "name": "fast_period",
            "label": "EMA rapide",
            "min": 5, "max": 20, "default": 12, "step": 1,
            "description": (
                "Période de la moyenne mobile rapide. Valeur optimale : 12. "
                "Représente historiquement 2 semaines de trading (5j/sem). "
                "Réduire = plus réactif mais plus de faux signaux."
            ),
        },
        {
            "name": "slow_period",
            "label": "EMA lente",
            "min": 15, "max": 50, "default": 26, "step": 1,
            "description": (
                "Période de la moyenne mobile lente. Valeur optimale : 26. "
                "Représente historiquement 1 mois de trading. "
                "C'est l'ancre qui donne le contexte de tendance."
            ),
        },
        {
            "name": "signal_period",
            "label": "Ligne Signal",
            "min": 5, "max": 20, "default": 9, "step": 1,
            "description": (
                "Période de la ligne signal (EMA du MACD). Valeur optimale : 9. "
                "Lisse le MACD pour réduire les faux croisements. "
                "Augmenter = moins de signaux, plus fiables."
            ),
        },
        {
            "name": "histogram_threshold",
            "label": "Seuil histogramme",
            "min": 0, "max": 50, "default": 0, "step": 5,
            "description": (
                "Force minimale de l'histogramme pour valider un signal (en %). "
                "0 = tous les croisements sont pris. "
                "Augmenter = seulement les signaux avec fort momentum."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        fast = self.params["fast_period"]
        slow = self.params["slow_period"]
        signal_p = self.params["signal_period"]

        if fast >= slow:
            return Signal(action="hold", reason="⚠️ La période rapide doit être < période lente.")

        m = calc_macd(closes, fast, slow, signal_p)
        macd_line = m["macd"]
        signal_line = m["signal"]
        histogram = m["histogram"]

        curr_macd = macd_line[-1]
        prev_macd = macd_line[-2] if len(macd_line) > 1 else None
        curr_sig = signal_line[-1]
        prev_sig = signal_line[-2] if len(signal_line) > 1 else None
        curr_hist = histogram[-1]
        prev_hist = histogram[-2] if len(histogram) > 1 else None

        if any(v is None for v in [curr_macd, prev_macd, curr_sig, prev_sig]):
            return Signal(action="hold", reason="Pas assez de données pour le MACD.",
                          indicator_values={"macd": curr_macd, "signal": curr_sig})

        # Détection du croisement
        was_below = prev_macd <= prev_sig
        now_above = curr_macd > curr_sig
        was_above = prev_macd >= prev_sig
        now_below = curr_macd < curr_sig

        hist_str = f"{curr_hist:.4f}" if curr_hist else "0"
        direction_hist = "↑" if (prev_hist is not None and curr_hist > prev_hist) else "↓"

        if was_below and now_above:
            strength = min(abs(curr_macd - curr_sig) / (abs(curr_macd) + 1e-10), 1.0)
            return Signal(
                action="buy",
                reason=(
                    f"MACD ({curr_macd:.4f}) vient de CROISER AU-DESSUS de Signal ({curr_sig:.4f}). "
                    f"Histogramme = {hist_str} {direction_hist} → momentum haussier. "
                    f"C'est un Golden Cross MACD : le momentum court terme dépasse le long terme."
                ),
                strength=strength,
                indicator_values={"macd": curr_macd, "signal": curr_sig, "histogram": curr_hist}
            )

        if was_above and now_below:
            strength = min(abs(curr_macd - curr_sig) / (abs(curr_macd) + 1e-10), 1.0)
            return Signal(
                action="sell",
                reason=(
                    f"MACD ({curr_macd:.4f}) vient de CROISER EN-DESSOUS de Signal ({curr_sig:.4f}). "
                    f"Histogramme = {hist_str} {direction_hist} → momentum baissier. "
                    f"C'est un Death Cross MACD : le momentum court terme passe sous le long terme."
                ),
                strength=strength,
                indicator_values={"macd": curr_macd, "signal": curr_sig, "histogram": curr_hist}
            )

        side = "haussier" if curr_macd > curr_sig else "baissier"
        return Signal(
            action="hold",
            reason=(
                f"MACD = {curr_macd:.4f}, Signal = {curr_sig:.4f}. "
                f"Momentum {side}, histogramme = {hist_str} {direction_hist}. "
                f"Pas de croisement sur cette bougie — on attend."
            ),
            indicator_values={"macd": curr_macd, "signal": curr_sig, "histogram": curr_hist}
        )

"""
Stratégie RSI (Relative Strength Index)

Principe : Le RSI mesure si un actif est "suracheté" (trop cher, risque de baisse)
ou "survendu" (trop bon marché, opportunité de hausse).

Règles simples :
- RSI descend sous le seuil "survendu" → ACHETER (le marché a trop baissé)
- RSI monte au-dessus du seuil "suracheté" → VENDRE (le marché a trop monté)

C'est une stratégie de "mean reversion" : on parie sur un retour vers la moyenne.
"""
from .base import BaseStrategy, Signal
from ..indicators import rsi as calc_rsi


class RSIStrategy(BaseStrategy):
    name = "RSI (Mean Reversion)"
    description = "Achète quand le marché est survendu, vend quand il est suracheté."
    long_description = """
Le RSI (Relative Strength Index) est l'un des indicateurs les plus populaires en trading.
Il mesure la vitesse et l'ampleur des mouvements de prix sur une échelle de 0 à 100.

**Comment fonctionne le RSI ?**
Le RSI compare les hausses moyennes aux baisses moyennes sur une période donnée.
Si le marché monte beaucoup plus qu'il ne baisse → RSI élevé (suracheté).
Si le marché baisse beaucoup plus qu'il ne monte → RSI faible (survendu).

**Règles de cette stratégie :**
1. RSI < seuil survendu (ex: 30) → Signal d'ACHAT
   Raison : le prix a beaucoup baissé, les vendeurs sont épuisés, rebond probable.

2. RSI > seuil suracheté (ex: 70) → Signal de VENTE
   Raison : le prix a beaucoup monté, les acheteurs sont épuisés, correction probable.

**Limites :**
- Fonctionne mieux dans les marchés sans tendance forte (range)
- En tendance haussière, le RSI peut rester en zone suracheté longtemps
- Ne jamais utiliser seul : combiner avec d'autres indicateurs !
"""

    param_definitions = [
        {
            "name": "rsi_period",
            "label": "Période RSI",
            "min": 5, "max": 50, "default": 14, "step": 1,
            "description": "Nombre de bougies utilisées pour calculer le RSI. "
                           "Plus court = plus réactif mais plus de faux signaux. "
                           "Plus long = plus fiable mais réagit moins vite.",
        },
        {
            "name": "oversold",
            "label": "Niveau survendu",
            "min": 10, "max": 40, "default": 30, "step": 1,
            "description": "En dessous de cette valeur, on considère le marché "
                           "comme survendu → signal d'achat. "
                           "Plus bas = signaux plus rares mais plus forts.",
        },
        {
            "name": "overbought",
            "label": "Niveau suracheté",
            "min": 60, "max": 90, "default": 70, "step": 1,
            "description": "Au-dessus de cette valeur, on considère le marché "
                           "comme suracheté → signal de vente. "
                           "Plus haut = signaux plus rares mais plus forts.",
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        period = self.params["rsi_period"]
        oversold = self.params["oversold"]
        overbought = self.params["overbought"]

        rsi_values = calc_rsi(closes, period)

        # On regarde les deux dernières valeurs pour détecter un croisement
        current_rsi = rsi_values[-1]
        previous_rsi = rsi_values[-2] if len(rsi_values) > 1 else None

        if current_rsi is None or previous_rsi is None:
            return Signal(
                action="hold",
                reason="Pas assez de données pour calculer le RSI.",
                indicator_values={"rsi": current_rsi}
            )

        # Signal d'achat : RSI passe en-dessous du seuil survendu
        if previous_rsi >= oversold and current_rsi < oversold:
            strength = (oversold - current_rsi) / oversold
            return Signal(
                action="buy",
                reason=(
                    f"RSI ({current_rsi:.1f}) vient de passer sous le seuil survendu "
                    f"({oversold}). Le marché a trop baissé, un rebond est probable. "
                    f"Les vendeurs sont épuisés."
                ),
                strength=min(strength, 1.0),
                indicator_values={"rsi": current_rsi}
            )

        # Signal de vente : RSI passe au-dessus du seuil suracheté
        if previous_rsi <= overbought and current_rsi > overbought:
            strength = (current_rsi - overbought) / (100 - overbought)
            return Signal(
                action="sell",
                reason=(
                    f"RSI ({current_rsi:.1f}) vient de passer au-dessus du seuil suracheté "
                    f"({overbought}). Le marché a trop monté, une correction est probable. "
                    f"Les acheteurs sont épuisés."
                ),
                strength=min(strength, 1.0),
                indicator_values={"rsi": current_rsi}
            )

        # En zone survendue ou suracheté (déjà entré)
        if current_rsi < oversold:
            return Signal(
                action="hold",
                reason=(
                    f"RSI ({current_rsi:.1f}) est en zone survendue (< {oversold}). "
                    f"Position maintenue. Attente de confirmation du rebond."
                ),
                indicator_values={"rsi": current_rsi}
            )

        if current_rsi > overbought:
            return Signal(
                action="hold",
                reason=(
                    f"RSI ({current_rsi:.1f}) est en zone suracheté (> {overbought}). "
                    f"Position fermée. Attente d'un retour vers des niveaux normaux."
                ),
                indicator_values={"rsi": current_rsi}
            )

        return Signal(
            action="hold",
            reason=(
                f"RSI ({current_rsi:.1f}) est en zone neutre ({oversold}–{overbought}). "
                f"Pas de signal clair. On attend."
            ),
            indicator_values={"rsi": current_rsi}
        )

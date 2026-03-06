"""
Stratégie Croisement de Moyennes Mobiles (MA Crossover)

Principe : On suit la tendance. Quand la moyenne mobile rapide passe
au-dessus de la lente → tendance haussière → on achète.
Quand elle passe en-dessous → tendance baissière → on vend.

C'est une stratégie "trend following" : on suit le mouvement au lieu
de parier sur un retournement.

Les deux croisements célèbres :
- Golden Cross : MA rapide croise au-dessus de MA lente → signal haussier
- Death Cross  : MA rapide croise en-dessous de MA lente → signal baissier
"""
from .base import BaseStrategy, Signal
from ..indicators import sma, ema


class MACrossoverStrategy(BaseStrategy):
    name = "Croisement MA (Trend Following)"
    description = "Achète sur un Golden Cross, vend sur un Death Cross."
    long_description = """
La stratégie de croisement de moyennes mobiles est l'une des plus anciennes
et des plus utilisées en trading. Elle repose sur une idée simple :
quand le prix récent (MA rapide) passe au-dessus du prix moyen long terme (MA lente),
c'est le signe que la tendance est haussière.

**Le Golden Cross :**
Quand la MA courte croise AU-DESSUS de la MA longue → les prix récents montent
plus vite que la moyenne → tendance haussière → ACHETER

**Le Death Cross :**
Quand la MA courte croise EN-DESSOUS de la MA longue → les prix récents baissent
par rapport à la moyenne → tendance baissière → VENDRE

**SMA vs EMA :**
- SMA (Simple) : toutes les bougies ont le même poids → plus stable, plus lente
- EMA (Exponentielle) : les bougies récentes comptent plus → plus réactive, plus de faux signaux

**Avantages de cette stratégie :**
- Facile à comprendre
- Capture les grandes tendances
- Bon rapport risque/rendement sur les marchés tendanciels

**Limites :**
- Génère beaucoup de faux signaux dans les marchés sans tendance (range)
- En retard sur les retournements (c'est normal, on suit la tendance)
"""

    param_definitions = [
        {
            "name": "fast_period",
            "label": "Période MA rapide",
            "min": 5, "max": 50, "default": 20, "step": 1,
            "description": "Nombre de bougies pour la moyenne mobile courte. "
                           "Cette MA réagit rapidement aux changements de prix. "
                           "Représente le 'court terme'.",
        },
        {
            "name": "slow_period",
            "label": "Période MA lente",
            "min": 20, "max": 200, "default": 50, "step": 1,
            "description": "Nombre de bougies pour la moyenne mobile longue. "
                           "Cette MA représente la tendance de fond. "
                           "Représente le 'long terme'.",
        },
        {
            "name": "ma_type",
            "label": "Type de moyenne",
            "type": "select",
            "options": ["SMA", "EMA"],
            "default": "EMA",
            "description": "SMA = Simple (toutes bougies ont le même poids). "
                           "EMA = Exponentielle (bougies récentes comptent plus). "
                           "L'EMA réagit plus vite mais génère plus de faux signaux.",
        },
    ]

    def _calc_ma(self, prices: list[float], period: int) -> list:
        ma_type = self.params.get("ma_type", "EMA")
        if ma_type == "SMA":
            return sma(prices, period)
        return ema(prices, period)

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        fast_period = self.params["fast_period"]
        slow_period = self.params["slow_period"]
        ma_type = self.params.get("ma_type", "EMA")

        if fast_period >= slow_period:
            return Signal(
                action="hold",
                reason="⚠️ La période rapide doit être inférieure à la période lente.",
            )

        fast_ma = self._calc_ma(closes, fast_period)
        slow_ma = self._calc_ma(closes, slow_period)

        # On a besoin d'au moins 2 valeurs valides pour détecter un croisement
        fast_curr = fast_ma[-1]
        fast_prev = fast_ma[-2] if len(fast_ma) > 1 else None
        slow_curr = slow_ma[-1]
        slow_prev = slow_ma[-2] if len(slow_ma) > 1 else None

        if any(v is None for v in [fast_curr, fast_prev, slow_curr, slow_prev]):
            return Signal(
                action="hold",
                reason="Pas assez de données pour calculer les moyennes mobiles.",
                indicator_values={"fast_ma": fast_curr, "slow_ma": slow_curr}
            )

        diff_curr = fast_curr - slow_curr
        diff_prev = fast_prev - slow_prev

        # Golden Cross : MA rapide croise au-dessus
        if diff_prev <= 0 and diff_curr > 0:
            strength = abs(diff_curr) / slow_curr
            return Signal(
                action="buy",
                reason=(
                    f"Golden Cross détecté ! La {ma_type}({fast_period}) = {fast_curr:.2f} "
                    f"vient de croiser AU-DESSUS de la {ma_type}({slow_period}) = {slow_curr:.2f}. "
                    f"La tendance court terme passe au-dessus du long terme → signal haussier fort."
                ),
                strength=min(strength * 100, 1.0),
                indicator_values={"fast_ma": fast_curr, "slow_ma": slow_curr}
            )

        # Death Cross : MA rapide croise en-dessous
        if diff_prev >= 0 and diff_curr < 0:
            strength = abs(diff_curr) / slow_curr
            return Signal(
                action="sell",
                reason=(
                    f"Death Cross détecté ! La {ma_type}({fast_period}) = {fast_curr:.2f} "
                    f"vient de croiser EN-DESSOUS de la {ma_type}({slow_period}) = {slow_curr:.2f}. "
                    f"La tendance court terme passe sous le long terme → signal baissier fort."
                ),
                strength=min(strength * 100, 1.0),
                indicator_values={"fast_ma": fast_curr, "slow_ma": slow_curr}
            )

        # Tendance en cours
        if diff_curr > 0:
            return Signal(
                action="hold",
                reason=(
                    f"Tendance haussière en cours. {ma_type}({fast_period}) = {fast_curr:.2f} "
                    f"est au-dessus de {ma_type}({slow_period}) = {slow_curr:.2f}. "
                    f"Pas de nouveau croisement, on maintient la position."
                ),
                indicator_values={"fast_ma": fast_curr, "slow_ma": slow_curr}
            )

        return Signal(
            action="hold",
            reason=(
                f"Tendance baissière en cours. {ma_type}({fast_period}) = {fast_curr:.2f} "
                f"est en-dessous de {ma_type}({slow_period}) = {slow_curr:.2f}. "
                f"Pas de nouveau croisement, on reste à l'écart."
            ),
            indicator_values={"fast_ma": fast_curr, "slow_ma": slow_curr}
        )

"""
Stratégie Stochastic RSI

Le StochRSI est un oscillateur "d'oscillateur" : il applique la logique
stochastique (position dans une plage) au RSI (lui-même un oscillateur).
Résultat : un indicateur ultra-sensible aux retournements à court terme.

Règles :
- %K croise %D vers le HAUT depuis la zone survendue (< 20) → ACHAT
- %K croise %D vers le BAS depuis la zone suracheté (> 80) → VENTE

Paramètres optimaux : rsi=14, stoch=14, K=3, D=3
(Standard utilisé par TradingView, validé sur de nombreux backtests)
"""
from .base import BaseStrategy, Signal
from ..indicators import stochastic_rsi as calc_stoch_rsi


class StochRSIStrategy(BaseStrategy):
    name = "Stochastic RSI (Précision+)"
    description = "Version améliorée du RSI, plus sensible. Idéal pour les entrées précises."
    long_description = """
Le Stochastic RSI a été développé par Tushar Chande et Stanley Kroll en 1994.
C'est un oscillateur de second ordre : il applique l'oscillateur Stochastique
au RSI, au lieu de l'appliquer directement aux prix.

**Pourquoi StochRSI plutôt que RSI seul ?**
- Le RSI peut rester en zone suracheté/survendu pendant des heures/jours
- Le StochRSI mesure PRÉCISÉMENT où se trouve le RSI dans sa propre plage
- Beaucoup plus rapide à identifier les retournements

**Composants :**
- **%K** = position du RSI actuel dans sa plage sur N périodes (0-100)
- **%D** = moyenne de %K sur 3 périodes (signal plus lisse)

**Règles de trading :**
1. %K < 20 (zone survendu) ET %K croise %D vers le **haut** → **ACHETER**
2. %K > 80 (zone suracheté) ET %K croise %D vers le **bas** → **VENDRE**
3. Signal plus fort si %K sort de la zone extrême (repasse 20 ou 80)

**Paramètres optimaux 14/14/3/3 :**
- rsi_period=14 : période RSI standard
- stoch_period=14 : fenêtre du stochastique
- smooth_k=3 : lissage de %K (réduit le bruit)
- smooth_d=3 : lissage de %D (ligne signal)
Plus le lissage est faible, plus les signaux sont nombreux (et risqués).

**Limites :**
- Peut générer beaucoup de signaux en marché range → augmenter les seuils à 25/75
- Moins fiable que le RSI seul sur les timeframes courts (< 15 minutes)
"""

    param_definitions = [
        {
            "name": "rsi_period",
            "label": "Période RSI",
            "min": 7, "max": 21, "default": 14, "step": 1,
            "description": (
                "Période du RSI de base. Optimal : 14. "
                "Réduire à 7 pour plus de sensibilité (scalping), "
                "augmenter à 21 pour moins de bruit (swing trading)."
            ),
        },
        {
            "name": "stoch_period",
            "label": "Période Stochastique",
            "min": 5, "max": 21, "default": 14, "step": 1,
            "description": (
                "Fenêtre pour calculer la plage min/max du RSI. Optimal : 14. "
                "C'est la mémoire du stochastique. "
                "Plus long = signaux plus rares mais plus significatifs."
            ),
        },
        {
            "name": "smooth_k",
            "label": "Lissage %K",
            "min": 1, "max": 5, "default": 3, "step": 1,
            "description": (
                "Lissage de la ligne %K (SMA). Optimal : 3. "
                "1 = pas de lissage (très réactif), "
                "3 = standard (bon équilibre), "
                "5 = très lisse (peu de signaux)."
            ),
        },
        {
            "name": "smooth_d",
            "label": "Lissage %D (Signal)",
            "min": 1, "max": 5, "default": 3, "step": 1,
            "description": (
                "Lissage de la ligne %D (signal). Optimal : 3. "
                "On entre quand %K croise %D. "
                "Plus grand = signaux plus tardifs mais plus fiables."
            ),
        },
        {
            "name": "oversold",
            "label": "Seuil survendu",
            "min": 10, "max": 30, "default": 20, "step": 5,
            "description": (
                "En dessous de ce seuil, on cherche un signal d'achat. Optimal : 20. "
                "Réduire à 10 pour des signaux plus rares et plus extrêmes."
            ),
        },
        {
            "name": "overbought",
            "label": "Seuil suracheté",
            "min": 70, "max": 90, "default": 80, "step": 5,
            "description": (
                "Au-dessus de ce seuil, on cherche un signal de vente. Optimal : 80. "
                "Augmenter à 90 pour des signaux plus rares et plus extrêmes."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        rsi_p = self.params["rsi_period"]
        stoch_p = self.params["stoch_period"]
        sk = self.params["smooth_k"]
        sd = self.params["smooth_d"]
        oversold = self.params["oversold"]
        overbought = self.params["overbought"]

        result = calc_stoch_rsi(closes, rsi_p, stoch_p, sk, sd)
        k_line = result["k"]
        d_line = result["d"]

        curr_k = k_line[-1]
        prev_k = k_line[-2] if len(k_line) > 1 else None
        curr_d = d_line[-1]
        prev_d = d_line[-2] if len(d_line) > 1 else None

        if any(v is None for v in [curr_k, prev_k, curr_d, prev_d]):
            return Signal(action="hold", reason="Pas assez de données pour le Stochastic RSI.",
                          indicator_values={"k": curr_k, "d": curr_d})

        vals = {"k": curr_k, "d": curr_d}

        # Signal d'achat : %K croise %D vers le haut depuis la zone survendue
        if prev_k <= prev_d and curr_k > curr_d and curr_k < overbought:
            zone_msg = f"depuis la zone survendue (< {oversold})" if prev_k < oversold else "zone neutre"
            strength = (oversold - min(curr_k, oversold)) / oversold if curr_k < oversold else 0.3
            return Signal(
                action="buy",
                reason=(
                    f"%K ({curr_k:.1f}) vient de CROISER AU-DESSUS de %D ({curr_d:.1f}) "
                    f"{zone_msg}. "
                    f"Le momentum du RSI s'inverse vers le haut → signal d'achat précis."
                ),
                strength=min(strength + 0.3, 1.0),
                indicator_values=vals
            )

        # Signal de vente : %K croise %D vers le bas depuis la zone suracheté
        if prev_k >= prev_d and curr_k < curr_d and curr_k > oversold:
            zone_msg = f"depuis la zone suracheté (> {overbought})" if prev_k > overbought else "zone neutre"
            strength = (max(curr_k, overbought) - overbought) / (100 - overbought) if curr_k > overbought else 0.3
            return Signal(
                action="sell",
                reason=(
                    f"%K ({curr_k:.1f}) vient de CROISER EN-DESSOUS de %D ({curr_d:.1f}) "
                    f"{zone_msg}. "
                    f"Le momentum du RSI s'inverse vers le bas → signal de vente précis."
                ),
                strength=min(strength + 0.3, 1.0),
                indicator_values=vals
            )

        zone = "suracheté" if curr_k > overbought else ("survendu" if curr_k < oversold else "neutre")
        return Signal(
            action="hold",
            reason=(
                f"StochRSI : %K = {curr_k:.1f}, %D = {curr_d:.1f}. "
                f"Zone {zone}. Pas de croisement de signal. "
                f"{'Surveiller un retournement imminent.' if zone != 'neutre' else 'Attente.'}"
            ),
            indicator_values=vals
        )

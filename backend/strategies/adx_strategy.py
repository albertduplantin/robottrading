"""
Stratégie ADX + DI (Average Directional Index)

L'ADX mesure la FORCE de la tendance, pas sa direction.
Les lignes DI+ et DI- donnent la direction.

Logique : n'entrer dans un trade que quand la tendance est forte (ADX > 25).
Beaucoup de pertes viennent de trades pris dans des marchés sans tendance.
L'ADX filtre ces situations.

Règle :
- ADX > 25 ET DI+ > DI- → tendance haussière forte → ACHETER
- ADX > 25 ET DI- > DI+ → tendance baissière forte → VENDRE
- ADX < 25 → marché sans tendance → ATTENDRE

Paramètres optimaux : period=14 (créateur : J. Welles Wilder, 1978)
"""
from .base import BaseStrategy, Signal
from ..indicators import adx as calc_adx


class ADXStrategy(BaseStrategy):
    name = "ADX + DI (Force de Tendance)"
    description = "N'entre dans un trade que si la tendance est assez forte. Filtre les faux signaux."
    long_description = """
L'ADX (Average Directional Index) a été créé par J. Welles Wilder en 1978.
C'est l'indicateur de référence pour mesurer la **force** d'une tendance.

**Important :** L'ADX ne dit PAS si la tendance est haussière ou baissière.
Il dit SEULEMENT si elle est forte ou faible.
La direction est donnée par les lignes DI+ et DI-.

**Les 3 lignes :**
- **ADX** (0-100) : force de la tendance
  - < 20 : pas de tendance (marché en range)
  - 20-25 : tendance faible qui se forme
  - 25-50 : tendance forte → c'est là qu'on trade
  - > 50 : tendance très forte (rare, risque de retournement)
- **DI+** : pression acheteuse (hausse)
- **DI-** : pression vendeuse (baisse)

**Signaux :**
1. ADX > 25 ET DI+ croise DI+ vers le haut → tendance haussière forte → **ACHETER**
2. ADX > 25 ET DI- croise DI+ vers le bas → tendance baissière forte → **VENDRE**
3. ADX < 20 → aucun signal (marché plat, risque élevé de faux signaux)

**La "règle des 40" :**
Si ADX + DI_dominant > 40, la tendance est exceptionnellement forte.

**Paramètre optimal : 14**
Wilder a calculé que 14 représente environ la moitié d'un cycle de marché
(28 jours divisé par 2). Cette valeur a résisté à des décennies de tests.

**Meilleur usage :**
Combiner avec une autre stratégie comme filtre :
"Je prends le signal RSI/MACD SEULEMENT si l'ADX > 25"
→ C'est exactement ce que fait le Combo dans Strategy Lab !
"""

    param_definitions = [
        {
            "name": "adx_period",
            "label": "Période ADX",
            "min": 7, "max": 28, "default": 14, "step": 1,
            "description": (
                "Période de calcul ADX. Optimal : 14 (Wilder original). "
                "Réduire = plus réactif mais plus de bruit. "
                "Augmenter = signaux plus rares mais plus fiables."
            ),
        },
        {
            "name": "adx_threshold",
            "label": "Seuil de force (ADX min)",
            "min": 15, "max": 40, "default": 25, "step": 5,
            "description": (
                "Force minimale de tendance pour entrer. Optimal : 25. "
                "< 25 = beaucoup de faux signaux en marché range. "
                "30+ = seulement les tendances très marquées."
            ),
        },
        {
            "name": "di_threshold",
            "label": "Seuil DI (écart min)",
            "min": 0, "max": 20, "default": 5, "step": 1,
            "description": (
                "Écart minimum entre DI+ et DI- pour confirmer la direction. "
                "0 = tout croisement, même minime. "
                "5 = l'indicateur dominant doit être de 5 points plus fort."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        if highs is None or lows is None:
            return Signal(action="hold", reason="ADX nécessite les données High/Low.")

        period = self.params["adx_period"]
        threshold = self.params["adx_threshold"]
        di_gap = self.params["di_threshold"]

        result = calc_adx(highs, lows, closes, period)
        adx_line = result["adx"]
        di_plus = result["di_plus"]
        di_minus = result["di_minus"]

        curr_adx = adx_line[-1]
        curr_dip = di_plus[-1]
        curr_dim = di_minus[-1]
        prev_dip = di_plus[-2] if len(di_plus) > 1 else None
        prev_dim = di_minus[-2] if len(di_minus) > 1 else None

        if any(v is None for v in [curr_adx, curr_dip, curr_dim]):
            return Signal(action="hold", reason="Pas assez de données pour l'ADX.",
                          indicator_values={"adx": curr_adx, "di_plus": curr_dip, "di_minus": curr_dim})

        vals = {"adx": curr_adx, "di_plus": curr_dip, "di_minus": curr_dim}

        # ADX trop faible : marché sans tendance
        if curr_adx < threshold:
            strength_label = "très faible" if curr_adx < 15 else "faible"
            return Signal(
                action="hold",
                reason=(
                    f"ADX = {curr_adx:.1f} (< {threshold}) → Tendance {strength_label}. "
                    f"DI+ = {curr_dip:.1f}, DI- = {curr_dim:.1f}. "
                    f"Marché en range, risque élevé de faux signaux. On ATTEND une tendance forte."
                ),
                indicator_values=vals
            )

        # Tendance forte : analyser la direction
        gap = curr_dip - curr_dim
        strength = min(curr_adx / 50, 1.0)

        # Signal haussier : DI+ croise DI- vers le haut avec ADX fort
        if prev_dip is not None and prev_dim is not None:
            was_below_di = prev_dip <= prev_dim
            now_above_di = curr_dip > curr_dim + di_gap

            if was_below_di and now_above_di:
                return Signal(
                    action="buy",
                    reason=(
                        f"ADX = {curr_adx:.1f} (> {threshold}) — Tendance FORTE. "
                        f"DI+ ({curr_dip:.1f}) vient de DÉPASSER DI- ({curr_dim:.1f}). "
                        f"Pression acheteuse supérieure à vendeuse → signal haussier puissant."
                    ),
                    strength=strength,
                    indicator_values=vals
                )

            was_above_di = prev_dip >= prev_dim
            now_below_di = curr_dim > curr_dip + di_gap

            if was_above_di and now_below_di:
                return Signal(
                    action="sell",
                    reason=(
                        f"ADX = {curr_adx:.1f} (> {threshold}) — Tendance FORTE. "
                        f"DI- ({curr_dim:.1f}) vient de DÉPASSER DI+ ({curr_dip:.1f}). "
                        f"Pression vendeuse supérieure à acheteuse → signal baissier puissant."
                    ),
                    strength=strength,
                    indicator_values=vals
                )

        # Tendance établie sans croisement récent
        dominant = "haussière (DI+)" if curr_dip > curr_dim else "baissière (DI-)"
        return Signal(
            action="hold",
            reason=(
                f"ADX = {curr_adx:.1f} → Tendance {dominant} forte. "
                f"DI+ = {curr_dip:.1f}, DI- = {curr_dim:.1f} (écart: {abs(gap):.1f}). "
                f"Tendance en cours, pas de nouveau croisement DI."
            ),
            indicator_values=vals
        )

"""
Stratégie VWAP Z-Score (Mean Reversion Statistique)

Le VWAP (Volume Weighted Average Price) est LE prix de référence des traders institutionnels.
Il représente le "prix juste" pondéré par les volumes réellement échangés.

Cette stratégie achète quand le prix s'éloigne statistiquement trop loin du VWAP
(z-score < -2) et vend quand il est trop haut (z-score > +2).

Logique : Si Goldman Sachs et autres fonds ont acheté en moyenne à X,
le prix a tendance à revenir vers X après une déviation excessive.
"""
from .base import BaseStrategy, Signal
from ..indicators import vwap_zscore as calc_vwap_zscore


class VWAPZScoreStrategy(BaseStrategy):
    name = "VWAP Z-Score (Stat)"
    description = "Mean reversion statistique basée sur le prix moyen institutionnel (VWAP) et l'écart-type."
    long_description = """
Le VWAP (Volume Weighted Average Price) est utilisé par tous les grands fonds
d'investissement comme benchmark de référence pour leurs ordres.

**Qu'est-ce que le VWAP ?**
VWAP = Σ(prix_typique × volume) / Σ(volume)
où prix_typique = (High + Low + Close) / 3

Contrairement à une simple moyenne des prix, le VWAP donne plus de poids aux
périodes à fort volume — là où les "gros joueurs" ont réellement tradé.

**Le Z-Score : mesure de déviation statistique**
Z = (prix - VWAP) / écart-type

Interprétation statistique :
- Z > +2 → le prix est à +2 écarts-types au-dessus du VWAP → statistiquement "cher"
- Z < -2 → le prix est à -2 écarts-types en-dessous du VWAP → statistiquement "bon marché"
- En statistiques : 95% des données sont dans la plage [-2, +2] d'une distribution normale

**Logique de la stratégie :**
1. Le prix monte très haut → gros vendeurs institutionnels s'activent → retour vers VWAP
2. Le prix chute très bas → gros acheteurs institutionnels s'activent → rebond vers VWAP
3. C'est la logique du "mean reversion" — le marché tend à revenir vers sa valeur "juste"

**Paramètres optimaux :**
- period=20 : fenêtre de calcul (4 semaines en daily = standard institutionnel)
- z_threshold=2.0 : seuil d'entrée (plus élevé = signaux plus rares mais plus forts)

**Avantages :**
- Utilise le volume — information cruciale souvent ignorée par les autres indicateurs
- Fondement statistique solide (théorie des probabilités gaussiennes)
- Niveau naturel de stop-loss : le VWAP lui-même

**Limites :**
- Moins efficace en tendance forte (le prix peut rester éloigné longtemps)
- Nécessite des données de volume fiables
"""

    param_definitions = [
        {
            "name": "period",
            "label": "Fenêtre VWAP (bougies)",
            "min": 10, "max": 50, "default": 20, "step": 5,
            "description": (
                "Nombre de bougies pour calculer le VWAP roulant. "
                "20 = standard institutionnel (4 semaines en daily). "
                "Plus long = VWAP plus stable mais moins réactif."
            ),
        },
        {
            "name": "z_threshold",
            "label": "Seuil Z-Score (×10)",
            "min": 10, "max": 35, "default": 20, "step": 5,
            "description": (
                "Z-Score minimal pour déclencher un signal (÷10). Ex: 20 = z=2.0. "
                "2.0 = 95% de confiance statistique (événement rare). "
                "3.0 = 99.7% (signaux très rares mais très forts)."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        if volumes is None or highs is None or lows is None:
            return Signal(
                action="hold",
                reason="VWAP Z-Score nécessite les données Volume, High et Low.",
            )

        period = self.params["period"]
        z_threshold = self.params["z_threshold"] / 10.0  # 20 → 2.0

        result = calc_vwap_zscore(highs, lows, closes, volumes, period)
        curr_z = result["zscore"][-1]
        prev_z = result["zscore"][-2] if len(result["zscore"]) > 1 else None
        curr_vwap = result["vwap"][-1]
        curr_upper = result["upper_2"][-1]
        curr_lower = result["lower_2"][-1]
        price = closes[-1]

        if curr_z is None or prev_z is None or curr_vwap is None:
            return Signal(
                action="hold",
                reason="Pas assez de données pour calculer le VWAP Z-Score.",
                indicator_values={"zscore": curr_z, "vwap": curr_vwap},
            )

        dist_pct = (price - curr_vwap) / curr_vwap * 100

        # Signal d'achat : Z-Score passe en-dessous du seuil négatif
        if prev_z >= -z_threshold and curr_z < -z_threshold:
            return Signal(
                action="buy",
                reason=(
                    f"Z-Score VWAP = {curr_z:.2f} (seuil : -{z_threshold}). "
                    f"Le prix ({price:.2f}) est {abs(dist_pct):.1f}% en-dessous du VWAP ({curr_vwap:.2f}). "
                    f"Déviation statistiquement excessive → retour probable vers le VWAP. "
                    f"Les acheteurs institutionnels s'activent à ce niveau."
                ),
                strength=min(abs(curr_z) / (z_threshold + 1), 1.0),
                indicator_values={"zscore": curr_z, "vwap": curr_vwap, "lower_2": curr_lower},
            )

        # Signal de vente : Z-Score passe au-dessus du seuil positif
        if prev_z <= z_threshold and curr_z > z_threshold:
            return Signal(
                action="sell",
                reason=(
                    f"Z-Score VWAP = {curr_z:.2f} (seuil : +{z_threshold}). "
                    f"Le prix ({price:.2f}) est {dist_pct:.1f}% au-dessus du VWAP ({curr_vwap:.2f}). "
                    f"Déviation statistiquement excessive → correction probable. "
                    f"Les vendeurs institutionnels s'activent à ce niveau."
                ),
                strength=min(curr_z / (z_threshold + 1), 1.0),
                indicator_values={"zscore": curr_z, "vwap": curr_vwap, "upper_2": curr_upper},
            )

        # Déjà en zone extrême (maintien)
        if curr_z < -z_threshold:
            return Signal(
                action="hold",
                reason=(
                    f"Z-Score = {curr_z:.2f} (zone survendue). "
                    f"Position maintenue. Prix {abs(dist_pct):.1f}% sous le VWAP ({curr_vwap:.2f})."
                ),
                indicator_values={"zscore": curr_z, "vwap": curr_vwap},
            )

        if curr_z > z_threshold:
            return Signal(
                action="hold",
                reason=(
                    f"Z-Score = {curr_z:.2f} (zone suracheté). "
                    f"Position fermée. Prix {dist_pct:.1f}% au-dessus du VWAP ({curr_vwap:.2f})."
                ),
                indicator_values={"zscore": curr_z, "vwap": curr_vwap},
            )

        return Signal(
            action="hold",
            reason=(
                f"Z-Score = {curr_z:.2f} (neutre). "
                f"Prix = {price:.2f}, VWAP = {curr_vwap:.2f} (écart : {dist_pct:+.1f}%). "
                f"Pas de déviation statistique significative. On attend."
            ),
            indicator_values={"zscore": curr_z, "vwap": curr_vwap},
        )

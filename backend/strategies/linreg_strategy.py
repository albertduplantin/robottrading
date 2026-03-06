"""
Stratégie Canal de Régression Linéaire (Linear Regression Channel — OLS)

Utilise les moindres carrés (Ordinary Least Squares) pour tracer une droite de
tendance pure + un canal de confiance statistique.

C'est la base de l'économétrie et de la finance quantitative.
Le R² (coefficient de détermination) mesure la force de la tendance.
"""
from .base import BaseStrategy, Signal
from ..indicators import linear_regression_channel as calc_lrc


class LinRegChannelStrategy(BaseStrategy):
    name = "Régression Linéaire (OLS)"
    description = "Canal statistique par moindres carrés : tendance pure + bandes de confiance. Entrée en rebond sur support statistique."
    long_description = """
La régression linéaire est la technique statistique fondamentale de l'économétrie.
Appliquée au trading, elle détermine la tendance "pure" des prix et identifie
les écarts statistiquement significatifs.

**Fondement mathématique (OLS — Ordinary Least Squares) :**
Pour une fenêtre de N prix, on trouve la droite y = a·x + b qui minimise
la somme des carrés des erreurs : min Σ(y_réel - y_prédit)²

- Pente a = Σ[(x-x̄)(y-ȳ)] / Σ(x-x̄)²
- Bandes supérieure/inférieure = droite ± num_std × écart-type des résidus

**Le R² (coefficient de détermination) :**
R² = 1 - Σ(résidus²) / Σ(y-ȳ)²
- R² = 1.0 → tendance parfaite (tous les points sur la droite)
- R² = 0.7 → 70% de la variance des prix expliquée par la tendance
- R² < 0.3 → pas de tendance → la stratégie n'émet pas de signal

**Le canal de régression :**
- Ligne médiane   : valeur prédite par l'OLS (tendance "pure")
- Bande supérieure: médiane + N × écart-type des résidus → résistance statistique
- Bande inférieure: médiane - N × écart-type des résidus → support statistique

**Signaux de cette stratégie :**
- Prix rebondit depuis la bande inférieure → ACHETER
  → Le prix était statistiquement "trop bas" par rapport à sa tendance
- Prix rebondit depuis la bande supérieure → VENDRE
  → Le prix était statistiquement "trop haut" par rapport à sa tendance
- R² faible → pas de tendance → signaux ignorés
- Pente positive = tendance haussière → favoriser les achats

**Avantages :**
- Fondement mathématique rigoureux (base de la finance quantitative)
- R² comme filtre de qualité : évite de trader dans des marchés chaotiques
- Le canal s'adapte à chaque période de calcul

**Limites :**
- Sensible à la période choisie (paramètre important)
- En retournement de tendance, la droite peut être temporairement à contre-courant
- Moins adapté aux marchés très volatils à court terme
"""

    param_definitions = [
        {
            "name": "period",
            "label": "Fenêtre de régression",
            "min": 20, "max": 100, "default": 50, "step": 5,
            "description": (
                "Nombre de bougies pour calculer la droite de régression. "
                "50 = 2 mois en daily (consensus standard). "
                "Plus long = tendance plus stable mais moins réactive aux changements."
            ),
        },
        {
            "name": "num_std",
            "label": "Largeur des bandes (×10)",
            "min": 10, "max": 30, "default": 20, "step": 5,
            "description": (
                "Largeur des bandes en nombre d'écarts-types (÷10). Ex: 20 = 2.0σ. "
                "2.0σ = rebonds dans les zones statistiquement extrêmes. "
                "1.5σ = plus de signaux, moins filtrés. 3.0σ = signaux rares mais très forts."
            ),
        },
        {
            "name": "min_r2",
            "label": "R² minimum (×100)",
            "min": 0, "max": 80, "default": 30, "step": 10,
            "description": (
                "R² minimum pour valider un signal (÷100). Ex: 30 = R²≥0.30. "
                "0 = pas de filtre (beaucoup de signaux). "
                "50 = tendance modérée requise. 70 = tendance forte requise (peu de signaux)."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        period = self.params["period"]
        num_std = self.params["num_std"] / 10.0
        min_r2 = self.params["min_r2"] / 100.0

        if len(closes) < period + 2:
            return Signal(
                action="hold",
                reason=f"Pas assez de données ({len(closes)} bougies, {period + 2} requises).",
            )

        result = calc_lrc(closes, period, num_std)
        curr_mid = result["midline"][-1]
        curr_upper = result["upper"][-1]
        curr_lower = result["lower"][-1]
        curr_slope = result["slope"][-1]
        curr_r2 = result["r2"][-1]
        prev_upper = result["upper"][-2] if len(result["upper"]) > 1 else None
        prev_lower = result["lower"][-2] if len(result["lower"]) > 1 else None
        price = closes[-1]
        prev_price = closes[-2]

        if curr_mid is None or curr_r2 is None:
            return Signal(
                action="hold",
                reason="Canal de régression en cours de calcul.",
                indicator_values={"midline": curr_mid, "r2": curr_r2},
            )

        r2_txt = f"R²={curr_r2:.2f}"
        slope_dir = "haussière" if curr_slope > 0 else "baissière"
        slope_txt = f"pente {slope_dir} ({curr_slope:.4f}/bougie)"

        # Filtre R² — tendance trop faible
        if curr_r2 < min_r2:
            return Signal(
                action="hold",
                reason=(
                    f"R²={curr_r2:.2f} < seuil {min_r2:.2f} — tendance trop faible pour trader. "
                    f"Canal : [{curr_lower:.2f}–{curr_upper:.2f}], médiane : {curr_mid:.2f}. "
                    f"On attend un marché avec une tendance plus claire."
                ),
                indicator_values={"midline": curr_mid, "r2": curr_r2, "slope": curr_slope},
            )

        # Signal d'achat : prix rebondit de la bande inférieure
        if prev_lower is not None and prev_price < prev_lower and price >= curr_lower:
            return Signal(
                action="buy",
                reason=(
                    f"Rebond sur le support statistique du canal. "
                    f"Prix ({price:.2f}) revient au-dessus de la bande inférieure ({curr_lower:.2f}). "
                    f"{r2_txt} → tendance fiable. {slope_txt}. "
                    f"Retour probable vers la médiane ({curr_mid:.2f})."
                ),
                strength=min(0.5 + curr_r2 * 0.5, 1.0),
                indicator_values={"midline": curr_mid, "lower": curr_lower, "r2": curr_r2},
            )

        # Signal de vente : prix rebondit de la bande supérieure
        if prev_upper is not None and prev_price > prev_upper and price <= curr_upper:
            return Signal(
                action="sell",
                reason=(
                    f"Rebond sur la résistance statistique du canal. "
                    f"Prix ({price:.2f}) repasse sous la bande supérieure ({curr_upper:.2f}). "
                    f"{r2_txt} → tendance fiable. {slope_txt}. "
                    f"Retour probable vers la médiane ({curr_mid:.2f})."
                ),
                strength=min(0.5 + curr_r2 * 0.5, 1.0),
                indicator_values={"midline": curr_mid, "upper": curr_upper, "r2": curr_r2},
            )

        # Position courante (attente de rebond)
        if price < curr_lower:
            pos_txt = f"Prix ({price:.2f}) en-dessous du canal (bande inf: {curr_lower:.2f}) — rebond potentiel."
        elif price > curr_upper:
            pos_txt = f"Prix ({price:.2f}) au-dessus du canal (bande sup: {curr_upper:.2f}) — retournement potentiel."
        else:
            dist_mid = (price - curr_mid) / curr_mid * 100
            pos_txt = f"Prix ({price:.2f}) dans le canal ({curr_lower:.2f}–{curr_upper:.2f}), {dist_mid:+.1f}% vs médiane."

        return Signal(
            action="hold",
            reason=f"{pos_txt} {r2_txt}, {slope_txt}. Attente d'un rebond sur les bandes.",
            indicator_values={"midline": curr_mid, "r2": curr_r2, "slope": curr_slope},
        )

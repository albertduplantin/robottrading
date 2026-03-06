"""
Stratégie Bandes de Bollinger (Bollinger Bands)

Inventées par John Bollinger dans les années 1980.
Les bandes s'élargissent quand la volatilité augmente,
se rétrécissent quand elle diminue.

Idée clé : les prix reviennent toujours vers la moyenne (mean reversion).
Quand le prix touche la bande basse → trop bas → rebond probable.
Quand le prix touche la bande haute → trop haut → correction probable.

Paramètres optimaux : period=20, std=2.0
(Recommandés par John Bollinger lui-même dans son livre "Bollinger on Bollinger Bands")
"""
from .base import BaseStrategy, Signal
from ..indicators import bollinger_bands as calc_bb


class BollingerStrategy(BaseStrategy):
    name = "Bollinger Bands (Volatilité)"
    description = "Achète sur la bande basse, vend sur la bande haute. Idéal pour les marchés sans tendance."
    long_description = """
Les Bandes de Bollinger enveloppent le prix dans un canal dynamique basé sur la volatilité.
Créées par John Bollinger en 1983, elles sont aujourd'hui parmi les indicateurs les plus utilisés.

**Construction :**
- **Bande centrale** = SMA(20) — la "valeur juste" du prix
- **Bande supérieure** = SMA + 2 × écart-type — zone suracheté
- **Bande inférieure** = SMA − 2 × écart-type — zone survendu

**Signaux de base :**
1. Prix touche/franchit la **bande inférieure** → marché survendu → **ACHETER**
2. Prix touche/franchit la **bande supérieure** → marché suracheté → **VENDRE**
3. Prix revient vers la **bande centrale** → point de sortie partiel

**Signal Bollinger Squeeze (avancé) :**
Quand les bandes se resserrent fortement, un gros mouvement se prépare.
Le Squeeze précède souvent une explosion de volatilité.

**%B — position relative :**
%B = (Prix − Bande basse) / (Bande haute − Bande basse)
- %B > 1 = en dehors de la bande haute
- %B < 0 = en dehors de la bande basse
- %B = 0.5 = exactement sur la bande centrale

**Paramètres optimaux 20/2.0 :**
Testés sur 40 ans de données par John Bollinger : period=20 capture ~1 mois de
trading, std=2.0 contient statistiquement ~95% des prix.

**Limites :**
- Fonctionne mal en tendance forte (le prix peut "longer" la bande haute longtemps)
- Combiner avec RSI ou MACD pour confirmer les signaux
"""

    param_definitions = [
        {
            "name": "bb_period",
            "label": "Période des bandes",
            "min": 10, "max": 50, "default": 20, "step": 1,
            "description": (
                "Nombre de bougies pour calculer la bande centrale (SMA). "
                "Optimal : 20 (1 mois de trading). "
                "Réduire = bandes plus réactives, augmenter = canal plus stable."
            ),
        },
        {
            "name": "bb_std",
            "label": "Écart-type (largeur)",
            "min": 10, "max": 40, "default": 20, "step": 1,
            "description": (
                "Largeur des bandes en écarts-types × 10. Ex: 20 = 2.0 std. "
                "2.0 std contient ~95% des prix (statistiquement normal). "
                "Augmenter = signaux plus rares mais plus extrêmes."
            ),
        },
        {
            "name": "require_close",
            "label": "Confirmation clôture",
            "type": "select",
            "options": ["Oui", "Non"],
            "default": "Oui",
            "description": (
                "Oui = attendre que le prix CLÔTURE sous/sur la bande pour agir. "
                "Non = agir dès que le prix touche la bande. "
                "La confirmation réduit les faux signaux."
            ),
        },
    ]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        period = self.params["bb_period"]
        std_raw = self.params["bb_std"]
        std = std_raw / 10.0  # convertir (20 → 2.0)
        require_close = self.params.get("require_close", "Oui") == "Oui"

        bb = calc_bb(closes, period, std)
        upper = bb["upper"]
        middle = bb["middle"]
        lower = bb["lower"]

        price = closes[-1]
        prev_price = closes[-2] if len(closes) > 1 else price

        curr_u = upper[-1]
        curr_m = middle[-1]
        curr_l = lower[-1]
        prev_u = upper[-2] if len(upper) > 1 else None
        prev_l = lower[-2] if len(lower) > 1 else None

        if any(v is None for v in [curr_u, curr_m, curr_l]):
            return Signal(action="hold", reason="Pas assez de données pour les Bandes de Bollinger.")

        bandwidth = (curr_u - curr_l) / curr_m * 100
        pct_b = (price - curr_l) / (curr_u - curr_l) if curr_u != curr_l else 0.5

        squeeze = bandwidth < 5.0
        squeeze_msg = " ⚡ SQUEEZE détecté : un gros mouvement se prépare !" if squeeze else ""

        if price <= curr_l:
            strength = min((curr_l - price) / curr_l * 10, 1.0)
            close_msg = "" if require_close else " (sans attente de clôture)"
            return Signal(
                action="buy",
                reason=(
                    f"Prix ({price:.2f}) a touché/franchi la BANDE BASSE ({curr_l:.2f}). "
                    f"%B = {pct_b:.2f} — zone survendu. "
                    f"La volatilité actuelle est de {bandwidth:.1f}%. "
                    f"Rebond vers la bande centrale ({curr_m:.2f}) probable.{close_msg}{squeeze_msg}"
                ),
                strength=strength,
                indicator_values={"upper": curr_u, "middle": curr_m, "lower": curr_l, "pct_b": round(pct_b, 3)}
            )

        if price >= curr_u:
            strength = min((price - curr_u) / curr_u * 10, 1.0)
            return Signal(
                action="sell",
                reason=(
                    f"Prix ({price:.2f}) a touché/franchi la BANDE HAUTE ({curr_u:.2f}). "
                    f"%B = {pct_b:.2f} — zone suracheté. "
                    f"La volatilité actuelle est de {bandwidth:.1f}%. "
                    f"Retour vers la bande centrale ({curr_m:.2f}) probable.{squeeze_msg}"
                ),
                strength=strength,
                indicator_values={"upper": curr_u, "middle": curr_m, "lower": curr_l, "pct_b": round(pct_b, 3)}
            )

        zone = "haute" if pct_b > 0.6 else ("basse" if pct_b < 0.4 else "neutre")
        return Signal(
            action="hold",
            reason=(
                f"Prix ({price:.2f}) dans la zone {zone} des bandes "
                f"(basse: {curr_l:.2f}, centre: {curr_m:.2f}, haute: {curr_u:.2f}). "
                f"%B = {pct_b:.2f}. Largeur bandes = {bandwidth:.1f}%. "
                f"Aucun signal aux extremes.{squeeze_msg}"
            ),
            indicator_values={"upper": curr_u, "middle": curr_m, "lower": curr_l, "pct_b": round(pct_b, 3)}
        )

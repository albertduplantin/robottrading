"""
Stratégie Combinée (Combo Strategy)

Combine plusieurs stratégies par un système de vote pondéré.
Chaque stratégie vote : +1 (BUY), -1 (SELL), 0 (HOLD).
Le score final décide de l'action.

Principe : si 3 stratégies sur 5 disent "acheter", c'est plus fiable
qu'une seule stratégie seule. C'est la sagesse des foules appliquée
aux indicateurs techniques.

Exemple de combinaisons gagnantes (backtests crypto) :
- RSI + MACD + Supertrend : trend + momentum + volatilité
- Bollinger + StochRSI + ADX : mean reversion avec filtre de tendance
"""
from .base import BaseStrategy, Signal
from . import STRATEGIES


class ComboStrategy(BaseStrategy):
    name = "Combo (Multi-Stratégies)"
    description = "Vote pondéré de plusieurs stratégies. Plus de consensus = signal plus fort."
    long_description = """
Le système Combo applique la "sagesse des foules" aux stratégies de trading.
Au lieu de suivre aveuglément un seul indicateur, on demande l'avis de plusieurs
et on prend la décision majoritaire.

**Comment ça fonctionne :**
1. Chaque stratégie sélectionnée analyse les données
2. Elle vote : BUY (+1), SELL (-1) ou HOLD (0)
3. Chaque vote est multiplié par le poids de la stratégie
4. Si le score total dépasse le seuil → signal d'achat/vente

**Exemple avec 3 stratégies égales (seuil = 2/3) :**
- RSI dit : BUY (+1)
- MACD dit : BUY (+1)
- ADX dit : HOLD (0)
→ Score = 2 ≥ seuil (2) → ACHETER ✅

**Exemple avec conflit :**
- RSI dit : BUY (+1)
- Bollinger dit : SELL (-1)
- Supertrend dit : HOLD (0)
→ Score = 0 → HOLD ⏸️ (les indicateurs se contredisent)

**Pourquoi combiner ?**
- Réduit les faux signaux (une seule stratégie est souvent fausse)
- Meilleur ratio risque/récompense sur les backtests historiques
- Chaque stratégie capture un aspect différent du marché :
  - RSI/StochRSI = momentum à court terme
  - MACD = momentum à moyen terme
  - Bollinger = volatilité et mean reversion
  - Supertrend/ADX = force et direction de la tendance

**Combinaison recommandée pour débuter :**
RSI + MACD + Supertrend avec seuil 2/3
"""

    param_definitions = []  # Les paramètres sont gérés dynamiquement par le frontend

    def __init__(self, params: dict = None):
        self.params = params or {}
        # Extraire les stratégies et leurs poids
        self.strategy_names = self.params.get("strategies", ["rsi", "macd"])
        self.weights = self.params.get("weights", {})
        self.consensus = self.params.get("consensus", 0.5)  # Fraction [0,1] des votes requis
        self._strategy_instances = {}

    def _get_instance(self, name: str) -> BaseStrategy:
        if name not in self._strategy_instances:
            cls = STRATEGIES.get(name)
            if cls is None or cls is ComboStrategy:
                return None
            # Paramètres spécifiques à cette stratégie dans le combo
            strat_params = self.params.get(f"params_{name}", {})
            self._strategy_instances[name] = cls(params=strat_params)
        return self._strategy_instances[name]

    def generate_signal(self, closes, highs=None, lows=None, volumes=None) -> Signal:
        votes = {}
        details = []
        total_weight = 0.0
        weighted_score = 0.0

        for name in self.strategy_names:
            instance = self._get_instance(name)
            if instance is None:
                continue

            try:
                sig = instance.generate_signal(closes, highs, lows, volumes)
            except Exception as e:
                continue

            vote = {"buy": 1, "sell": -1, "hold": 0}.get(sig.action, 0)
            weight = self.weights.get(name, 1.0)
            total_weight += weight
            weighted_score += vote * weight * sig.strength

            icon = "📈" if vote == 1 else ("📉" if vote == -1 else "⏸️")
            display_name = instance.name.split("(")[0].strip()
            details.append(f"{icon} {display_name} : {sig.action.upper()} (force: {sig.strength:.0%})")
            votes[name] = vote

        if total_weight == 0:
            return Signal(action="hold", reason="Aucune stratégie active dans le combo.")

        normalized_score = weighted_score / total_weight
        n_buy = sum(1 for v in votes.values() if v == 1)
        n_sell = sum(1 for v in votes.values() if v == -1)
        n_hold = sum(1 for v in votes.values() if v == 0)
        n_total = len(votes)

        details_str = "\n".join(details)
        score_str = f"Score = {normalized_score:+.2f}"

        if normalized_score >= self.consensus:
            return Signal(
                action="buy",
                reason=(
                    f"Consensus HAUSSIER : {n_buy}/{n_total} stratégies votent BUY. "
                    f"{score_str} (seuil: >{self.consensus:.1f}).\n{details_str}"
                ),
                strength=min(normalized_score, 1.0),
                indicator_values=votes
            )

        if normalized_score <= -self.consensus:
            return Signal(
                action="sell",
                reason=(
                    f"Consensus BAISSIER : {n_sell}/{n_total} stratégies votent SELL. "
                    f"{score_str} (seuil: <{-self.consensus:.1f}).\n{details_str}"
                ),
                strength=min(abs(normalized_score), 1.0),
                indicator_values=votes
            )

        return Signal(
            action="hold",
            reason=(
                f"Pas de consensus ({n_buy} BUY, {n_sell} SELL, {n_hold} HOLD). "
                f"{score_str}. Les stratégies se contredisent → prudence.\n{details_str}"
            ),
            indicator_values=votes
        )

    def get_info(self) -> dict:
        info = super().get_info()
        info["strategy_names"] = self.strategy_names
        return info

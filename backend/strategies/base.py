"""
Classe de base pour toutes les stratégies de trading.

Une stratégie = un ensemble de règles qui décident :
- QUAND acheter (signal BUY)
- QUAND vendre (signal SELL)
- POURQUOI (explication pédagogique)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


@dataclass
class Signal:
    """
    Un signal de trading généré par une stratégie.

    action  : "buy", "sell" ou "hold" (ne rien faire)
    reason  : explication en français de pourquoi ce signal a été généré
    strength: force du signal entre 0 et 1 (1 = très fort)
    """
    action: Literal["buy", "sell", "hold"]
    reason: str
    strength: float = 1.0
    indicator_values: dict = None


class BaseStrategy(ABC):
    """
    Classe abstraite dont héritent toutes les stratégies.
    Chaque stratégie doit implémenter :
    - name : nom de la stratégie
    - description : explication pour l'utilisateur
    - default_params : paramètres par défaut avec leur description
    - generate_signal() : logique principale
    """

    name: str = "Base Strategy"
    description: str = ""
    long_description: str = ""

    # Définition des paramètres ajustables (pour les sliders)
    param_definitions: list[dict] = []
    # Exemple :
    # [{"name": "rsi_period", "label": "Période RSI", "min": 5, "max": 50,
    #   "default": 14, "step": 1, "description": "Nombre de bougies pour calculer le RSI"}]

    def __init__(self, params: dict = None):
        self.params = self._merge_defaults(params or {})

    def _merge_defaults(self, params: dict) -> dict:
        """Fusionne les paramètres donnés avec les valeurs par défaut."""
        defaults = {p["name"]: p["default"] for p in self.param_definitions}
        defaults.update(params)
        return defaults

    @abstractmethod
    def generate_signal(self, closes: list[float], highs: list[float] = None,
                        lows: list[float] = None, volumes: list[float] = None) -> Signal:
        """
        Analyse les données de prix et retourne un signal de trading.
        C'est le cœur de la stratégie.
        """
        pass

    def get_info(self) -> dict:
        """Retourne toutes les infos de la stratégie (pour l'interface web)."""
        return {
            "name": self.name,
            "description": self.description,
            "long_description": self.long_description,
            "params": self.params,
            "param_definitions": self.param_definitions,
        }

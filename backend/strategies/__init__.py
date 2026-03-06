from .rsi_strategy import RSIStrategy
from .ma_crossover import MACrossoverStrategy
from .macd_strategy import MACDStrategy
from .bollinger_strategy import BollingerStrategy
from .stoch_rsi_strategy import StochRSIStrategy
from .supertrend_strategy import SupertrendStrategy
from .adx_strategy import ADXStrategy
from .ichimoku_strategy import IchimokuStrategy
from .vwap_zscore_strategy import VWAPZScoreStrategy
from .linreg_strategy import LinRegChannelStrategy

STRATEGIES = {
    "rsi":          RSIStrategy,
    "ma_crossover": MACrossoverStrategy,
    "macd":         MACDStrategy,
    "bollinger":    BollingerStrategy,
    "stoch_rsi":    StochRSIStrategy,
    "supertrend":   SupertrendStrategy,
    "adx":          ADXStrategy,
    "ichimoku":     IchimokuStrategy,
    "vwap_zscore":  VWAPZScoreStrategy,
    "linreg":       LinRegChannelStrategy,
}

# Import combo après STRATEGIES pour éviter la référence circulaire
from .combo_strategy import ComboStrategy
STRATEGIES["combo"] = ComboStrategy


def get_strategy(name: str, params: dict = None):
    """Instancie une stratégie par son nom."""
    cls = STRATEGIES.get(name)
    if cls is None:
        raise ValueError(f"Stratégie inconnue : '{name}'. Disponibles : {list(STRATEGIES.keys())}")
    return cls(params=params)

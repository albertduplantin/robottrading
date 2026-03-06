"""
Paper Trader — moteur de paper trading en tâche asyncio de fond.

Chaque session active tourne dans sa propre tâche asyncio.
Elle se réveille périodiquement, vérifie les nouvelles bougies,
génère un signal, et gère la position virtuelle (entrée/SL/TP/sortie).
"""

import asyncio
import json
import logging

from .database import (
    get_paper_session,
    get_paper_position,
    log_paper_signal,
    open_paper_position,
    close_paper_position,
    update_paper_session_state,
)

logger = logging.getLogger(__name__)

# Interval de vérification par timeframe (en secondes)
CHECK_INTERVALS = {
    "1m":  30,
    "5m":  60,
    "15m": 120,
    "1h":  300,
    "4h":  900,
    "1d":  1800,
}
DEFAULT_INTERVAL = 600


def _get_strategy(strategy_name: str, params: dict):
    """Instancie une stratégie depuis son nom et ses paramètres."""
    from .strategies import STRATEGIES
    cls = STRATEGIES.get(strategy_name)
    if cls is None:
        raise ValueError(f"Stratégie inconnue : {strategy_name}")
    return cls(params=params)


async def _fetch_ohlcv(symbol: str, timeframe: str, limit: int = 300):
    """Récupère les bougies OHLCV de façon asynchrone."""
    from .exchange import fetch_ohlcv
    return await fetch_ohlcv(symbol, timeframe, limit)


async def _check_session(session_id: int):
    """
    Vérifie une session : nouvelle bougie ? → générer signal → gérer position.
    """
    session = get_paper_session(session_id)
    if not session or session["status"] != "active":
        return

    try:
        ohlcv = await _fetch_ohlcv(session["symbol"], session["timeframe"], 300)
    except Exception as e:
        logger.warning("paper_trader: fetch_ohlcv error session %d: %s", session_id, e)
        return

    if not ohlcv or len(ohlcv) < 52:
        return

    last_ts = ohlcv[-1][0]
    if last_ts <= session["last_candle_ts"]:
        return  # Pas de nouvelle bougie fermée

    # Utiliser les bougies fermées (exclure la bougie en cours de formation)
    candles = ohlcv[:-1]
    closes  = [c[4] for c in candles]
    highs   = [c[2] for c in candles]
    lows    = [c[3] for c in candles]
    volumes = [c[5] for c in candles]

    try:
        params = json.loads(session["strategy_params"])
        strategy = _get_strategy(session["strategy_name"], params)
        signal = strategy.generate_signal(closes, highs, lows, volumes)
    except Exception as e:
        logger.warning("paper_trader: signal error session %d: %s", session_id, e)
        return

    price = closes[-1]
    log_paper_signal(session_id, last_ts, signal.action, price,
                     (signal.reason or "")[:300])

    position = get_paper_position(session_id)
    sl_pct = session["stop_loss_pct"]
    tp_pct = session["take_profit_pct"]

    if signal.action == "buy" and position is None:
        # Ouvrir une position : quantité selon risque 2% du capital
        risk_amount = session["initial_capital"] * 0.02
        qty = risk_amount / (price * sl_pct) if sl_pct > 0 else 0.0
        open_paper_position(session_id, price, last_ts, qty,
                            (signal.reason or "")[:300])

    elif signal.action == "sell" and position is not None:
        close_paper_position(session_id, price, last_ts, "signal")

    elif position is not None:
        # Vérifier SL/TP sur la dernière bougie fermée
        sl_price = position["entry_price"] * (1 - sl_pct)
        tp_price = position["entry_price"] * (1 + tp_pct)
        last_low  = lows[-1]
        last_high = highs[-1]
        if last_low <= sl_price:
            close_paper_position(session_id, sl_price, last_ts, "stop_loss")
        elif last_high >= tp_price:
            close_paper_position(session_id, tp_price, last_ts, "take_profit")

    update_paper_session_state(session_id, last_ts, signal.action)


async def paper_trading_loop(session_id: int):
    """
    Tâche asyncio persistante pour une session paper trading.
    Vérifie périodiquement les nouvelles bougies et gère la position.
    """
    logger.info("paper_trader: démarrage session %d", session_id)
    while True:
        try:
            await _check_session(session_id)
        except asyncio.CancelledError:
            logger.info("paper_trader: session %d annulée", session_id)
            break
        except Exception as e:
            logger.exception("paper_trader: erreur session %d: %s", session_id, e)

        session = get_paper_session(session_id)
        if not session or session["status"] != "active":
            logger.info("paper_trader: session %d arrêtée", session_id)
            break

        interval = CHECK_INTERVALS.get(session["timeframe"], DEFAULT_INTERVAL)
        await asyncio.sleep(interval)

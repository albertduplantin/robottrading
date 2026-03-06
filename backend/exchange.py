"""
Wrapper ccxt pour Binance Testnet (paper trading gratuit).

Binance Testnet = un exchange simulé qui fonctionne exactement comme le vrai
mais avec de la fausse monnaie. Parfait pour apprendre sans risque.
"""
import asyncio
import os
import ccxt
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


def create_exchange(testnet: bool = True) -> ccxt.binance:
    """
    Crée et retourne une instance de l'exchange Binance.
    testnet=True → paper trading (aucun argent réel)
    testnet=False → trading réel (attention !)
    """
    exchange = ccxt.binance({
        "apiKey": os.getenv("BINANCE_API_KEY", ""),
        "secret": os.getenv("BINANCE_API_SECRET", ""),
        "enableRateLimit": True,  # respecte les limites de l'API (obligatoire)
        "options": {"defaultType": "spot"},
    })

    if testnet:
        # Pointe vers le testnet Binance (fausse monnaie)
        exchange.set_sandbox_mode(True)

    return exchange


# Instance globale pour le trading (testnet / réel selon config)
_exchange = None

# Instance séparée pour les données de marché publiques (toujours l'API réelle)
# Les données OHLCV sont des endpoints publics : pas besoin de clé API,
# et le testnet Binance n'a que très peu d'historique (quelques semaines max).
_data_exchange = None


def get_exchange() -> ccxt.binance:
    """Exchange pour les ordres (testnet ou réel selon TRADING_MODE)."""
    global _exchange
    if _exchange is None:
        mode = os.getenv("TRADING_MODE", "testnet")
        _exchange = create_exchange(testnet=(mode == "testnet"))
    return _exchange


def get_data_exchange() -> ccxt.binance:
    """
    Exchange dédié aux données de marché publiques (OHLCV, ticker).
    Utilise toujours la vraie API Binance (pas le testnet) car :
    1. Ces endpoints sont publics — aucune clé API nécessaire
    2. Le testnet Binance n'a pas d'historique long (< 1 mois de bougies)
    3. Les données historiques sont identiques en testnet et en production
    """
    global _data_exchange
    if _data_exchange is None:
        _data_exchange = ccxt.binance({
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        })
    return _data_exchange


async def fetch_ohlcv(symbol: str, timeframe: str = "1h", limit: int = 200) -> list:
    """
    Récupère les bougies OHLCV (Open, High, Low, Close, Volume).

    symbol    : paire de trading, ex: "BTC/USDT"
    timeframe : durée de chaque bougie ("1m", "5m", "1h", "4h", "1d")
    limit     : nombre de bougies à récupérer

    Retourne une liste de listes : [timestamp, open, high, low, close, volume]
    Utilise l'API publique Binance (pas le testnet) pour avoir l'historique complet.
    """
    exchange = get_data_exchange()
    try:
        # asyncio.to_thread évite de bloquer l'event loop uvicorn
        ohlcv = await asyncio.to_thread(
            lambda: exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
        )
        return ohlcv
    except ccxt.NetworkError as e:
        raise RuntimeError(f"Erreur réseau lors de la connexion à Binance : {e}")
    except ccxt.ExchangeError as e:
        raise RuntimeError(f"Erreur Binance : {e}")


async def fetch_ticker(symbol: str) -> dict:
    """
    Récupère le prix actuel et les stats 24h pour une paire.
    """
    exchange = get_data_exchange()
    ticker = await asyncio.to_thread(lambda: exchange.fetch_ticker(symbol))
    return {
        "symbol": symbol,
        "price": ticker["last"],
        "change_24h": ticker["percentage"],
        "high_24h": ticker["high"],
        "low_24h": ticker["low"],
        "volume_24h": ticker["quoteVolume"],
    }


async def place_order(symbol: str, side: str, quantity: float, price: float = None) -> dict:
    """
    Passe un ordre d'achat ou de vente.

    side     : "buy" ou "sell"
    quantity : quantité de la crypto (ex: 0.001 BTC)
    price    : None = ordre au marché, sinon ordre limite

    En mode testnet, cet ordre n'utilise pas d'argent réel.
    """
    exchange = get_exchange()
    order_type = "limit" if price else "market"

    order = exchange.create_order(
        symbol=symbol,
        type=order_type,
        side=side,
        amount=quantity,
        price=price,
    )
    return order

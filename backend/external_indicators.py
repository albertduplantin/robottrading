"""
Indicateurs Contextuels Externes

Ces indicateurs ne viennent pas des prix de la crypto elle-même,
mais du contexte macroéconomique et du sentiment de marché.

Ils permettent de répondre à la question :
"L'environnement global est-il favorable au trading ?"

Toutes les sources utilisées sont GRATUITES et sans clé API :
- alternative.me (Fear & Greed)
- CoinGecko (dominance BTC)
- Binance API publique (funding rate)
- yfinance (VIX, DXY) — si installé
"""
import httpx
from datetime import datetime

TIMEOUT = 10.0  # secondes


async def get_fear_greed() -> dict:
    """
    Fear & Greed Index (Indice Peur & Cupidité)

    Mesure le sentiment global du marché crypto sur une échelle 0-100.
    Calculé à partir de : volatilité, momentum, dominance BTC, médias sociaux, sondages.

    Interprétation :
    0-24  = Peur Extrême  → souvent un creux de marché → opportunité d'achat
    25-49 = Peur          → marché pessimiste
    50    = Neutre
    51-74 = Cupidité      → marché optimiste
    75-100= Cupidité Extrême → souvent un sommet → prudence !

    Source : https://api.alternative.me/fng/ (gratuit, pas de clé requise)
    """
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get("https://api.alternative.me/fng/?limit=1")
            data = resp.json()["data"][0]
            value = int(data["value"])
            classification = data["value_classification"]

            if value <= 24:
                signal = "bullish"
                interpretation = (
                    f"Peur Extrême ({value}/100). Les investisseurs paniquent. "
                    f"Historiquement, c'est souvent un CREUX DE MARCHÉ. "
                    f"Warren Buffett : 'Sois cupide quand les autres ont peur.'"
                )
            elif value <= 49:
                signal = "neutral"
                interpretation = (
                    f"Peur ({value}/100). Le marché est pessimiste. "
                    f"Opportunités possibles mais confirme avec les indicateurs techniques."
                )
            elif value <= 74:
                signal = "neutral"
                interpretation = (
                    f"Cupidité ({value}/100). Le marché est optimiste. "
                    f"Rester dans les trades mais commencer à prendre des profits."
                )
            else:
                signal = "bearish"
                interpretation = (
                    f"Cupidité Extrême ({value}/100). Tout le monde veut acheter. "
                    f"Historiquement, c'est souvent un SOMMET DE MARCHÉ. "
                    f"Prudence — réduire les positions."
                )

            return {
                "name": "Fear & Greed Index",
                "value": value,
                "label": classification,
                "signal": signal,
                "interpretation": interpretation,
                "source": "alternative.me",
                "updated": data.get("timestamp", ""),
            }
    except Exception as e:
        return _error_indicator("Fear & Greed Index", str(e))


async def get_btc_dominance() -> dict:
    """
    Dominance du Bitcoin (% de la capitalisation totale crypto)

    Mesure quelle part du marché crypto total est occupée par Bitcoin.

    Interprétation :
    > 60% = Bitcoin domine → mauvais pour les altcoins → trader BTC seulement
    50-60% = Équilibre → altcoins peuvent performer
    < 50%  = Alt Season → les altcoins surperforment Bitcoin
    Hausse rapide = "flight to safety" vers BTC (signal baissier altcoins)
    Baisse rapide = argent qui va vers les altcoins (alt season)

    Source : CoinGecko API (gratuit, sans clé)
    """
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get(
                "https://api.coingecko.com/api/v3/global",
                headers={"Accept": "application/json"}
            )
            data = resp.json()["data"]
            btc_dom = data["market_cap_percentage"]["btc"]
            total_mcap = data["total_market_cap"]["usd"]
            change_24h = data["market_cap_change_percentage_24h_usd"]

            if btc_dom >= 60:
                signal = "neutral"
                interpretation = (
                    f"Dominance BTC élevée ({btc_dom:.1f}%). "
                    f"Bitcoin absorbe la plupart des capitaux → altcoins sous-performent. "
                    f"Préférer les trades BTC/ETH."
                )
            elif btc_dom >= 45:
                signal = "bullish"
                interpretation = (
                    f"Dominance BTC équilibrée ({btc_dom:.1f}%). "
                    f"Bon contexte pour trader les altcoins aussi."
                )
            else:
                signal = "bullish"
                interpretation = (
                    f"Dominance BTC faible ({btc_dom:.1f}%). "
                    f"ALT SEASON possible ! Les altcoins surperforment. "
                    f"Opportunités sur ETH, BNB, SOL, etc."
                )

            return {
                "name": "Dominance Bitcoin",
                "value": round(btc_dom, 1),
                "label": f"{btc_dom:.1f}%",
                "signal": signal,
                "interpretation": interpretation,
                "extra": {
                    "total_market_cap_usd": total_mcap,
                    "market_change_24h": round(change_24h, 2),
                },
                "source": "CoinGecko",
            }
    except Exception as e:
        return _error_indicator("Dominance Bitcoin", str(e))


async def get_vix() -> dict:
    """
    VIX — Indice de Volatilité CBOE (surnommé "indice de la peur")

    Mesure la volatilité anticipée du S&P 500 pour les 30 prochains jours.
    Bien que ce soit un indicateur boursier US, il impacte fortement la crypto.

    Interprétation :
    < 15  = Complacence → marché US calme, souvent favorable à la crypto
    15-25 = Normal → conditions neutres
    25-35 = Nervosité → prudence sur les actifs risqués (crypto incluse)
    > 35  = Panique → creux potentiel mais très volatile → risque élevé

    Corrélation : quand VIX monte fort → crypto baisse souvent (risk-off)
    Source : yfinance (^VIX) — gratuit
    """
    try:
        import yfinance as yf
        vix = yf.Ticker("^VIX")
        hist = vix.history(period="2d")
        if hist.empty:
            raise ValueError("Données VIX indisponibles")

        value = round(float(hist["Close"].iloc[-1]), 2)
        prev = float(hist["Close"].iloc[-2]) if len(hist) > 1 else value
        change = round((value - prev) / prev * 100, 2)

        if value < 15:
            signal = "bullish"
            interpretation = (
                f"VIX faible ({value}). Marché US très calme. "
                f"Environnement favorable aux actifs risqués comme la crypto. "
                f"Les investisseurs sont confiants."
            )
        elif value < 25:
            signal = "neutral"
            interpretation = (
                f"VIX normal ({value}). Marché US dans une zone standard. "
                f"Pas d'alerte particulière. Suivre les indicateurs techniques."
            )
        elif value < 35:
            signal = "neutral"
            interpretation = (
                f"VIX élevé ({value}). Nervosité sur les marchés US. "
                f"La crypto peut baisser par corrélation. Réduire la taille des positions."
            )
        else:
            signal = "bearish"
            interpretation = (
                f"VIX très élevé ({value}) — Panique sur les marchés ! "
                f"Historiquement, ces niveaux précèdent des rebonds forts... "
                f"mais à court terme : risque de chute crypto. "
                f"Attendre que le VIX se calme avant d'entrer."
            )

        return {
            "name": "VIX (Peur des marchés US)",
            "value": value,
            "label": str(value),
            "signal": signal,
            "interpretation": interpretation,
            "change_24h": change,
            "source": "Yahoo Finance (CBOE)",
        }
    except ImportError:
        return _error_indicator("VIX", "yfinance non installé (pip install yfinance)")
    except Exception as e:
        return _error_indicator("VIX", str(e))


async def get_dxy() -> dict:
    """
    DXY — Indice du Dollar Américain

    Mesure la force du dollar US par rapport à un panier de 6 devises majeures.
    La relation Dollar/Crypto est généralement inverse :
    - Dollar fort → les investisseurs fuient la crypto (risk-off)
    - Dollar faible → la crypto devient plus attractive (risk-on)

    Logique économique :
    Beaucoup de crypto est évaluée en USD. Si le dollar monte,
    il "coûte plus cher" d'acheter de la crypto → pression baissière.

    Source : yfinance (DX-Y.NYB) — gratuit
    """
    try:
        import yfinance as yf
        dxy = yf.Ticker("DX-Y.NYB")
        hist = dxy.history(period="5d")
        if hist.empty:
            raise ValueError("Données DXY indisponibles")

        value = round(float(hist["Close"].iloc[-1]), 2)
        prev = float(hist["Close"].iloc[-5]) if len(hist) >= 5 else float(hist["Close"].iloc[0])
        change_5d = round((value - prev) / prev * 100, 2)

        if change_5d >= 1.0:
            signal = "bearish"
            interpretation = (
                f"DXY en hausse ({value}, +{change_5d}% sur 5j). "
                f"Dollar qui se renforce → pression baissière sur la crypto. "
                f"Surveiller les corrections."
            )
        elif change_5d <= -1.0:
            signal = "bullish"
            interpretation = (
                f"DXY en baisse ({value}, {change_5d}% sur 5j). "
                f"Dollar qui s'affaiblit → favorable à la crypto et aux actifs risqués. "
                f"Environnement plutôt bullish."
            )
        else:
            signal = "neutral"
            interpretation = (
                f"DXY stable ({value}, {change_5d:+.2f}% sur 5j). "
                f"Le dollar n'exerce pas de pression particulière sur la crypto."
            )

        return {
            "name": "DXY (Force du Dollar)",
            "value": value,
            "label": str(value),
            "signal": signal,
            "interpretation": interpretation,
            "change_5d": change_5d,
            "source": "Yahoo Finance",
        }
    except ImportError:
        return _error_indicator("DXY", "yfinance non installé (pip install yfinance)")
    except Exception as e:
        return _error_indicator("DXY", str(e))


async def get_funding_rate(symbol: str = "BTC/USDT") -> dict:
    """
    Funding Rate Binance (Taux de Financement)

    Dans le trading de futures crypto, les "longs" (acheteurs) et les "shorts"
    (vendeurs) se paient mutuellement toutes les 8h selon le déséquilibre.

    - Funding Rate positif élevé → trop de longs → ils paient les shorts
      → marché suracheté → possible correction
    - Funding Rate négatif → trop de shorts → ils paient les longs
      → marché survendu → possible rebond

    C'est un indicateur de SENTIMENT des traders professionnels sur les futures.
    Source : Binance API publique (gratuit)
    """
    try:
        import ccxt
        exchange = ccxt.binance({"enableRateLimit": True})
        markets = exchange.load_markets()

        # Convertir BTC/USDT → BTC/USDT:USDT (format futures)
        perp_symbol = symbol.replace("/", "/") + ":USDT"
        if ":" not in symbol:
            base = symbol.split("/")[0]
            perp_symbol = f"{base}/USDT:USDT"

        funding = exchange.fetch_funding_rate(perp_symbol)
        rate = float(funding.get("fundingRate", 0)) * 100  # En pourcentage

        if rate > 0.1:
            signal = "bearish"
            interpretation = (
                f"Funding Rate élevé (+{rate:.3f}% / 8h). "
                f"Les longs (acheteurs) paient fortement les shorts. "
                f"Marché suracheté par les traders avec levier → correction possible. "
                f"Annualisé : {rate * 3 * 365:.1f}% par an."
            )
        elif rate > 0.01:
            signal = "neutral"
            interpretation = (
                f"Funding Rate modéré (+{rate:.3f}% / 8h). "
                f"Légère pression haussière des futures. Marché équilibré."
            )
        elif rate >= -0.01:
            signal = "neutral"
            interpretation = (
                f"Funding Rate neutre ({rate:+.3f}% / 8h). "
                f"Équilibre entre longs et shorts. Pas de déséquilibre notable."
            )
        else:
            signal = "bullish"
            interpretation = (
                f"Funding Rate négatif ({rate:.3f}% / 8h). "
                f"Les shorts (vendeurs) paient les longs. "
                f"Marché survendu en futures → rebond possible. "
                f"Signal contrarian bullish."
            )

        return {
            "name": f"Funding Rate {symbol}",
            "value": round(rate, 4),
            "label": f"{rate:+.3f}%",
            "signal": signal,
            "interpretation": interpretation,
            "source": "Binance Futures",
        }
    except Exception as e:
        return _error_indicator(f"Funding Rate {symbol}", str(e))


async def get_all_external(symbol: str = "BTC/USDT") -> dict:
    """
    Récupère tous les indicateurs externes en parallèle.
    Retourne un dict avec l'état de chaque indicateur et un score global.
    """
    import asyncio

    results = await asyncio.gather(
        get_fear_greed(),
        get_btc_dominance(),
        get_vix(),
        get_dxy(),
        get_funding_rate(symbol),
        return_exceptions=True,
    )

    indicators = []
    for r in results:
        if isinstance(r, Exception):
            continue
        indicators.append(r)

    # Calcul du score global de sentiment
    signal_map = {"bullish": 1, "neutral": 0, "bearish": -1, "error": 0}
    scores = [signal_map.get(ind.get("signal", "neutral"), 0) for ind in indicators]
    avg_score = sum(scores) / len(scores) if scores else 0

    if avg_score >= 0.4:
        global_signal = "bullish"
        global_msg = "Contexte macro globalement favorable."
    elif avg_score <= -0.4:
        global_signal = "bearish"
        global_msg = "Contexte macro défavorable — prudence accrue recommandée."
    else:
        global_signal = "neutral"
        global_msg = "Contexte macro mixte — suivre les signaux techniques."

    return {
        "indicators": indicators,
        "global_score": round(avg_score, 2),
        "global_signal": global_signal,
        "global_message": global_msg,
        "updated_at": datetime.utcnow().isoformat(),
    }


def _error_indicator(name: str, error: str) -> dict:
    return {
        "name": name,
        "value": None,
        "label": "N/A",
        "signal": "error",
        "interpretation": f"Données temporairement indisponibles : {error[:80]}",
        "source": "—",
    }

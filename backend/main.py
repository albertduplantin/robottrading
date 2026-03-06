"""
Serveur principal FastAPI — Robot de Trading Pédagogique

FastAPI est un framework web Python moderne qui permet de créer
facilement des APIs (interfaces de communication entre le frontend et le backend).

Lancer le serveur :
  uvicorn backend.main:app --reload --port 8000

Puis ouvrir : http://localhost:8000
"""
import asyncio
import json
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from .database import (
    init_db, get_trades, save_trade,
    save_optimization_cache, load_optimization_cache,
    create_paper_session, get_active_paper_sessions, get_all_paper_sessions,
    get_paper_session, stop_paper_session, delete_paper_session,
    get_paper_signals, get_paper_trades, get_paper_position,
    get_watchlist, add_to_watchlist, remove_from_watchlist,
    save_user_strategy_config, get_user_strategy_config,
    get_all_user_strategy_configs, delete_user_strategy_config,
)
from .exchange import fetch_ohlcv, fetch_ticker
from .indicators import compute_all
from .strategies import get_strategy, STRATEGIES
from .backtester import run_backtest
from .optimizer import optimize as run_optimize, optimize_all as run_optimize_all, _run_grid_search, PARAM_GRIDS_FAST, PARAM_GRIDS
from .external_indicators import get_all_external
from .risk_manager import (
    calculate_position_size,
    calculate_stop_loss,
    calculate_take_profit,
    calculate_risk_reward,
    simulate_scenarios,
)
from .paper_trader import paper_trading_loop


# ─── Démarrage / Arrêt ───────────────────────────────────────────────────────

# Tâches asyncio actives pour le paper trading {session_id: Task}
active_paper_tasks: dict[int, asyncio.Task] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise la base de données et reprend les sessions paper trading actives."""
    init_db()
    # Reprendre les sessions paper trading qui étaient actives avant le redémarrage
    for session in get_active_paper_sessions():
        task = asyncio.create_task(paper_trading_loop(session["id"]))
        active_paper_tasks[session["id"]] = task
    yield
    # Annuler toutes les tâches actives proprement à l'arrêt
    for task in active_paper_tasks.values():
        task.cancel()
    if active_paper_tasks:
        await asyncio.gather(*active_paper_tasks.values(), return_exceptions=True)


app = FastAPI(
    title="Robot de Trading Pédagogique",
    description="Apprendre le trading de façon interactive",
    version="1.0.0",
    lifespan=lifespan,
)

# Servir les fichiers statiques (CSS, JS)
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
app.mount("/static", StaticFiles(directory=os.path.join(FRONTEND_DIR, "static")), name="static")


# ─── Page principale ─────────────────────────────────────────────────────────

@app.get("/")
async def root():
    """Sert la page HTML principale."""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ─── Modèles Pydantic (validation des données entrantes) ─────────────────────

class BacktestRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    limit: int = 500
    strategy: str = "rsi"
    params: dict = {}
    initial_capital: float = 1000.0
    risk_per_trade: float = 2.0
    stop_loss_pct: float = 3.0
    take_profit_pct: float = 6.0


class PositionSizeRequest(BaseModel):
    capital: float
    risk_pct: float
    entry_price: float
    stop_loss_price: float


class RiskRewardRequest(BaseModel):
    entry_price: float
    stop_loss_price: float
    take_profit_price: float


class ScenarioRequest(BaseModel):
    capital: float = 1000.0
    risk_pct: float = 2.0
    n_trades: int = 20


class OptimizeRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    limit: int = 500
    strategy: str = "rsi"
    initial_capital: float = 1000.0
    risk_per_trade: float = 2.0
    stop_loss_pct: float = 3.0
    take_profit_pct: float = 6.0


class OptimizeAllRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "1d"    # Daily par défaut = ~2.7 ans
    limit: int = 1000        # ~2.7 ans de données
    initial_capital: float = 1000.0
    risk_per_trade: float = 2.0
    stop_loss_pct: float = 3.0
    take_profit_pct: float = 6.0


class ComboBacktestRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "1h"
    limit: int = 500
    strategies: list = ["rsi", "macd"]
    weights: dict = {}
    consensus: float = 0.5
    params_per_strategy: dict = {}
    initial_capital: float = 1000.0
    risk_per_trade: float = 2.0
    stop_loss_pct: float = 3.0
    take_profit_pct: float = 6.0


class PaperSessionRequest(BaseModel):
    name: str = "Session"
    symbol: str = "BTC/USDT"
    timeframe: str = "4h"
    strategy_name: str = "rsi"
    strategy_params: dict = {}
    initial_capital: float = 1000.0
    stop_loss_pct: float = 0.03
    take_profit_pct: float = 0.06


# ─── Routes API ──────────────────────────────────────────────────────────────

@app.get("/api/strategies")
async def list_strategies():
    """
    Liste toutes les stratégies disponibles avec leurs paramètres.
    Utilisé par le Strategy Lab pour afficher les sliders.
    """
    result = {}
    for key, cls in STRATEGIES.items():
        instance = cls()
        result[key] = instance.get_info()
    return result


@app.get("/api/prices/{symbol:path}")
async def get_prices(symbol: str, timeframe: str = "1h", limit: int = 200):
    """
    Récupère les bougies OHLCV pour une paire.

    symbol    : ex: BTC/USDT (le :path permet le slash dans l'URL)
    timeframe : 1m, 5m, 15m, 1h, 4h, 1d
    limit     : nombre de bougies (max 1000)
    """
    try:
        ohlcv = await fetch_ohlcv(symbol, timeframe, min(limit, 1000))
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "candles": [
                {
                    "time": c[0] // 1000,  # Convertit ms → secondes (pour TradingView)
                    "open": c[1],
                    "high": c[2],
                    "low": c[3],
                    "close": c[4],
                    "volume": c[5],
                }
                for c in ohlcv
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ticker/{symbol:path}")
async def get_ticker(symbol: str):
    """Prix actuel et stats 24h d'une paire."""
    try:
        return await fetch_ticker(symbol)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/indicators")
async def get_indicators(body: dict):
    """
    Calcule les indicateurs techniques pour une paire avec des paramètres custom.
    Appelé en temps réel quand l'utilisateur bouge un slider.
    """
    symbol = body.get("symbol", "BTC/USDT")
    timeframe = body.get("timeframe", "1h")
    limit = body.get("limit", 200)
    params = body.get("params", {})
    strategy_name = body.get("strategy", "rsi")

    try:
        ohlcv = await fetch_ohlcv(symbol, timeframe, limit)
        closes = [c[4] for c in ohlcv]
        highs = [c[2] for c in ohlcv]
        lows = [c[3] for c in ohlcv]

        indicators = compute_all(closes, params)

        # Générer le signal actuel de la stratégie
        strategy = get_strategy(strategy_name, params)
        signal = strategy.generate_signal(closes, highs, lows)

        return {
            "indicators": indicators,
            "signal": {
                "action": signal.action,
                "reason": signal.reason,
                "strength": signal.strength,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/backtest")
async def backtest(req: BacktestRequest):
    """
    Lance un backtest complet avec la stratégie et les paramètres donnés.

    Retourne :
    - La courbe d'équité (comment le capital a évolué)
    - La liste de tous les trades
    - Les métriques de performance
    """
    try:
        ohlcv = await fetch_ohlcv(req.symbol, req.timeframe, req.limit)
        strategy = get_strategy(req.strategy, req.params)
        results = run_backtest(
            ohlcv=ohlcv,
            strategy=strategy,
            initial_capital=req.initial_capital,
            risk_per_trade=req.risk_per_trade / 100,
            stop_loss_pct=req.stop_loss_pct / 100,
            take_profit_pct=req.take_profit_pct / 100,
        )
        # Convertir les timestamps ms → secondes pour le frontend
        for point in results["equity_curve"]:
            if point["time"] > 1e10:
                point["time"] = point["time"] // 1000
        for trade in results["trades"]:
            for key in ["entry_time", "exit_time"]:
                if trade[key] and trade[key] > 1e10:
                    trade[key] = trade[key] // 1000
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/signal/{strategy}/{symbol:path}")
async def get_signal(strategy: str, symbol: str, timeframe: str = "1h", params: str = "{}"):
    """
    Génère le signal actuel d'une stratégie sur une paire.
    Utilisé par le dashboard pour afficher la recommandation en temps réel.
    """
    try:
        ohlcv = await fetch_ohlcv(symbol, timeframe, 200)
        closes = [c[4] for c in ohlcv]
        highs = [c[2] for c in ohlcv]
        lows = [c[3] for c in ohlcv]
        p = json.loads(params)
        strat = get_strategy(strategy, p)
        signal = strat.generate_signal(closes, highs, lows)
        return {
            "action": signal.action,
            "reason": signal.reason,
            "strength": signal.strength,
            "indicator_values": signal.indicator_values,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Risk Manager ─────────────────────────────────────────────────────────────

@app.post("/api/risk/position-size")
async def position_size(req: PositionSizeRequest):
    """Calcule la taille de position optimale selon la règle du % de risque."""
    try:
        return calculate_position_size(
            req.capital, req.risk_pct, req.entry_price, req.stop_loss_price
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/risk/risk-reward")
async def risk_reward(req: RiskRewardRequest):
    """Calcule et évalue le ratio risque/récompense d'un trade."""
    try:
        return calculate_risk_reward(
            req.entry_price, req.stop_loss_price, req.take_profit_price
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/risk/scenarios")
async def scenarios(req: ScenarioRequest):
    """Simule différents scénarios de performance selon le taux de réussite."""
    return simulate_scenarios(req.capital, req.risk_pct, req.n_trades)


# ─── Trades ──────────────────────────────────────────────────────────────────

@app.get("/api/trades")
async def trades():
    """Récupère l'historique des trades enregistrés."""
    return get_trades(50)


# ─── Optimiseur ───────────────────────────────────────────────────────────────

@app.post("/api/optimize")
async def optimize(req: OptimizeRequest):
    """
    Optimise les paramètres d'une stratégie par grid search.

    Teste toutes les combinaisons de paramètres prédéfinies et retourne
    les meilleures selon un score composite (Sharpe + rendement - drawdown).
    """
    try:
        ohlcv = await fetch_ohlcv(req.symbol, req.timeframe, req.limit)
        results = await run_optimize(
            ohlcv=ohlcv,
            strategy_name=req.strategy,
            initial_capital=req.initial_capital,
            risk_per_trade=req.risk_per_trade / 100,
            stop_loss_pct=req.stop_loss_pct / 100,
            take_profit_pct=req.take_profit_pct / 100,
        )
        return {"results": results, "strategy": req.strategy}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/optimize/all")
async def optimize_all_strategies(req: OptimizeAllRequest):
    """
    Optimise TOUTES les stratégies sur les mêmes données historiques.

    Utilise par défaut 1000 bougies journalières (~2.7 ans) pour une
    analyse robuste. Retourne les meilleurs paramètres pour chaque stratégie.
    """
    try:
        ohlcv = await fetch_ohlcv(req.symbol, req.timeframe, req.limit)
        results = await run_optimize_all(
            ohlcv=ohlcv,
            initial_capital=req.initial_capital,
            risk_per_trade=req.risk_per_trade / 100,
            stop_loss_pct=req.stop_loss_pct / 100,
            take_profit_pct=req.take_profit_pct / 100,
        )
        return {
            "symbol": req.symbol,
            "timeframe": req.timeframe,
            "period_years": round(req.limit / 365, 1),
            "results": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/optimize/all/stream")
async def optimize_all_stream(
    symbol: str = "BTC/USDT",
    timeframe: str = "1d",
    limit: int = 500,
    initial_capital: float = 1000.0,
    risk_per_trade: float = 2.0,
    stop_loss_pct: float = 3.0,
    take_profit_pct: float = 6.0,
    deep: bool = False,
):
    """
    Streaming SSE : optimise les 10 stratégies et envoie chaque résultat
    dès qu'il est prêt. La barre de progression se remplit en temps réel.

    deep=False (défaut) : PARAM_GRIDS_FAST — 3 combos/stratégie (~15s)
    deep=True           : PARAM_GRIDS      — grille complète (~1-2min)

    Retourne des événements Server-Sent Events (text/event-stream) :
      {"type": "strategy_done", "strategy": "rsi", "result": {...}}
      {"type": "complete"}
      {"type": "error", "message": "..."}
    """
    grids = PARAM_GRIDS if deep else PARAM_GRIDS_FAST

    async def event_generator():
        # 1. Télécharger les données OHLCV (non-bloquant grâce à asyncio.to_thread)
        try:
            ohlcv = await fetch_ohlcv(symbol, timeframe, limit)
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            return

        # 2. Lancer les 10 stratégies en parallèle dans des threads
        strategies = ["rsi", "ma_crossover", "macd", "bollinger", "stoch_rsi", "supertrend", "adx",
                      "ichimoku", "vwap_zscore", "linreg"]

        tasks = {
            name: asyncio.create_task(
                asyncio.to_thread(
                    _run_grid_search,
                    ohlcv, name, initial_capital,
                    risk_per_trade / 100, stop_loss_pct / 100, take_profit_pct / 100,
                    1, grids,
                )
            )
            for name in strategies
        }

        # 3. Envoyer un événement dès que chaque stratégie termine
        name_by_task = {v: k for k, v in tasks.items()}
        pending = set(tasks.values())

        while pending:
            try:
                done, pending = await asyncio.wait(
                    pending, return_when=asyncio.FIRST_COMPLETED, timeout=5.0
                )
            except asyncio.CancelledError:
                break

            if not done:
                # Aucune tâche terminée en 5s → heartbeat pour maintenir la connexion SSE
                # (mode approfondi peut prendre 30-60s par stratégie)
                yield ": heartbeat\n\n"
                continue

            for task in done:
                name = name_by_task[task]
                try:
                    result = task.result()
                    data = {
                        "type": "strategy_done",
                        "strategy": name,
                        "result": result[0] if result else None,
                    }
                except Exception:
                    data = {"type": "strategy_done", "strategy": name, "result": None}
                yield f"data: {json.dumps(data)}\n\n"

        yield f"data: {json.dumps({'type': 'complete'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ─── Indicateurs Externes ─────────────────────────────────────────────────────

@app.get("/api/external")
async def external_indicators(symbol: str = "BTC/USDT"):
    """
    Récupère les indicateurs contextuels externes (macro + sentiment).

    Retourne : Fear & Greed, Dominance BTC, VIX, DXY, Funding Rate
    avec interprétations pédagogiques et un score global de sentiment.
    """
    try:
        return await get_all_external(symbol)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Backtest Combo ──────────────────────────────────────────────────────────

@app.post("/api/backtest/combo")
async def backtest_combo(req: ComboBacktestRequest):
    """
    Lance un backtest d'une stratégie combinée (système de vote).

    Plusieurs stratégies votent sur chaque bougie. Le signal final
    est basé sur le consensus pondéré de toutes les stratégies.
    """
    try:
        from .strategies import get_strategy
        ohlcv = await fetch_ohlcv(req.symbol, req.timeframe, req.limit)

        # Construire la ComboStrategy avec les stratégies demandées
        combo_params = {
            "strategies": req.strategies,
            "weights": req.weights,
            "consensus": req.consensus,
        }
        # Aplatir params_per_strategy → params_{name} (format attendu par ComboStrategy)
        for strat_name, strat_params in req.params_per_strategy.items():
            combo_params[f"params_{strat_name}"] = strat_params
        strategy = get_strategy("combo", combo_params)

        results = run_backtest(
            ohlcv=ohlcv,
            strategy=strategy,
            initial_capital=req.initial_capital,
            risk_per_trade=req.risk_per_trade / 100,
            stop_loss_pct=req.stop_loss_pct / 100,
            take_profit_pct=req.take_profit_pct / 100,
        )
        for point in results["equity_curve"]:
            if point["time"] > 1e10:
                point["time"] = point["time"] // 1000
        for trade in results["trades"]:
            for key in ["entry_time", "exit_time"]:
                if trade[key] and trade[key] > 1e10:
                    trade[key] = trade[key] // 1000
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── Cache d'optimisation persistant ─────────────────────────────────────────

@app.post("/api/optimization/cache")
async def save_optim_cache(body: dict):
    """Sauvegarde les résultats d'optimisation en base de données (remplace localStorage)."""
    symbol    = body.get("symbol", "BTC/USDT")
    timeframe = body.get("timeframe", "1d")
    mode      = body.get("mode", "fast")
    results   = body.get("results")
    if results is None:
        raise HTTPException(status_code=400, detail="Champ 'results' manquant")
    save_optimization_cache(symbol, timeframe, mode, results)
    return {"ok": True}


@app.get("/api/optimization/cache")
async def load_optim_cache(symbol: str, timeframe: str = "1d", mode: str = "fast"):
    """Charge les résultats d'optimisation depuis la base de données."""
    result = load_optimization_cache(symbol, timeframe, mode)
    return result or {}


# ─── Paper Trading ────────────────────────────────────────────────────────────

@app.post("/api/paper/sessions")
async def create_session(req: PaperSessionRequest):
    """Crée une nouvelle session paper trading et démarre la surveillance en arrière-plan."""
    session_id = create_paper_session(
        name=req.name,
        symbol=req.symbol,
        timeframe=req.timeframe,
        strategy_name=req.strategy_name,
        params=req.strategy_params,
        capital=req.initial_capital,
        sl=req.stop_loss_pct,
        tp=req.take_profit_pct,
    )
    task = asyncio.create_task(paper_trading_loop(session_id))
    active_paper_tasks[session_id] = task
    return {"id": session_id, "status": "active"}


@app.get("/api/paper/sessions")
async def list_sessions():
    """Liste toutes les sessions paper trading."""
    return get_all_paper_sessions()


@app.get("/api/paper/sessions/{session_id}")
async def get_session_detail(session_id: int):
    """Détails complets d'une session : signal actuel, position, trades, historique."""
    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")

    signals  = get_paper_signals(session_id, limit=50)
    trades   = get_paper_trades(session_id)
    position = get_paper_position(session_id)

    # Calcul du P&L live si position ouverte
    if position:
        # Enrichir avec le prix actuel si disponible (best-effort)
        try:
            ticker = await fetch_ticker(session["symbol"])
            current_price = ticker.get("last", position["entry_price"])
            position["current_price"] = current_price
            position["live_pnl_pct"] = (
                (current_price - position["entry_price"]) / position["entry_price"] * 100
            )
        except Exception:
            pass

    # Statistiques globales
    n_trades   = len(trades)
    n_wins     = sum(1 for t in trades if t["pnl_pct"] > 0)
    total_pnl  = sum(t["pnl_pct"] for t in trades)
    win_rate   = round(n_wins / n_trades * 100, 1) if n_trades else 0

    return {
        "session": session,
        "current_signal": signals[0] if signals else None,
        "open_position":  position,
        "closed_trades":  trades,
        "signals_history": signals,
        "stats": {
            "total_trades": n_trades,
            "win_rate":     win_rate,
            "total_pnl_pct": round(total_pnl, 2),
        },
    }


@app.delete("/api/paper/sessions/{session_id}")
async def stop_session(session_id: int):
    """Arrête une session paper trading."""
    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")
    stop_paper_session(session_id)
    task = active_paper_tasks.pop(session_id, None)
    if task:
        task.cancel()
    return {"ok": True}


@app.delete("/api/paper/sessions/{session_id}/purge")
async def purge_session(session_id: int):
    """Supprime définitivement une session et tous ses trades/signaux."""
    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")
    # Arrêter la tâche si active
    task = active_paper_tasks.pop(session_id, None)
    if task:
        task.cancel()
    delete_paper_session(session_id)
    return {"ok": True}


@app.post("/api/paper/sessions/{session_id}/check")
async def check_session_now(session_id: int):
    """Force une vérification immédiate de la session (nouvelle bougie / signal)."""
    from .paper_trader import _check_session
    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")
    try:
        await _check_session(session_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"ok": True}


@app.get("/api/paper/sessions/{session_id}/chart")
async def get_session_chart(session_id: int):
    """
    Retourne les bougies OHLCV + les marqueurs buy/sell pour le graphique de décision.
    """
    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")
    try:
        ohlcv = await fetch_ohlcv(session["symbol"], session["timeframe"], 200)
        candles = [
            {"time": c[0] // 1000, "open": c[1], "high": c[2], "low": c[3], "close": c[4]}
            for c in ohlcv
        ]
        signals = get_paper_signals(session_id, limit=200)
        markers = []
        for sig in signals:
            if sig["action"] == "buy":
                markers.append({
                    "time": sig["candle_ts"] // 1000,
                    "position": "belowBar",
                    "color": "#2ecc71",
                    "shape": "arrowUp",
                    "text": f"BUY @ {sig['price']:.2f}",
                })
            elif sig["action"] == "sell":
                markers.append({
                    "time": sig["candle_ts"] // 1000,
                    "position": "aboveBar",
                    "color": "#e74c3c",
                    "shape": "arrowDown",
                    "text": f"SELL @ {sig['price']:.2f}",
                })
        markers.sort(key=lambda m: m["time"])
        return {"candles": candles, "markers": markers}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/paper/sessions/{session_id}/indicators")
async def get_session_indicators(session_id: int):
    """
    Retourne les données des indicateurs techniques pour la visualisation pédagogique.
    Chaque stratégie génère ses propres données (RSI, MACD, Bollinger, etc.)
    avec une description en français expliquant comment la stratégie fonctionne.
    """
    from .indicators import (
        rsi as calc_rsi, sma, ema, macd as calc_macd,
        bollinger_bands, stochastic_rsi, supertrend as calc_supertrend,
        adx as calc_adx, ichimoku as calc_ichimoku,
        vwap_zscore as calc_vwap, linear_regression_channel as calc_linreg,
    )

    session = get_paper_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session introuvable")

    strat  = session["strategy_name"]
    params = json.loads(session.get("strategy_params") or "{}")

    try:
        ohlcv = await fetch_ohlcv(session["symbol"], session["timeframe"], 300)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur OHLCV: {e}")

    timestamps = [c[0] for c in ohlcv]
    opens   = [c[1] for c in ohlcv]
    highs   = [c[2] for c in ohlcv]
    lows    = [c[3] for c in ohlcv]
    closes  = [c[4] for c in ohlcv]
    volumes = [c[5] for c in ohlcv]

    candles = [
        {"time": int(ts // 1000), "open": o, "high": h, "low": l, "close": c}
        for ts, o, h, l, c in zip(timestamps, opens, highs, lows, closes)
    ]

    result: dict = {"candles": candles, "strategy_name": strat}

    if strat == "rsi":
        period     = params.get("rsi_period", 14)
        oversold   = params.get("oversold",   30)
        overbought = params.get("overbought", 70)
        result.update({
            "chart_type":   "oscillator",
            "display_name": f"RSI ({period})",
            "indicators":   {"rsi": calc_rsi(closes, period), "oversold": oversold, "overbought": overbought},
            "description":  (
                f"Le RSI ({period} périodes) mesure la vitesse des mouvements de prix (0-100). "
                f"RSI < {oversold} → marché <b>survendu</b> → pression acheteuse → achat. "
                f"RSI > {overbought} → marché <b>suracheté</b> → pression vendeuse → vente. "
                f"Basé sur le ratio gains moyens / pertes moyennes sur {period} bougies."
            ),
        })

    elif strat == "ma_crossover":
        fast_p  = params.get("fast_period", 20)
        slow_p  = params.get("slow_period", 50)
        ma_type = params.get("ma_type", "sma")
        fn      = ema if ma_type == "ema" else sma
        result.update({
            "chart_type":   "overlay",
            "display_name": f"MA Crossover ({ma_type.upper()} {fast_p}/{slow_p})",
            "indicators":   {
                "fast": fn(closes, fast_p), "slow": fn(closes, slow_p),
                "fast_label": f"{ma_type.upper()}({fast_p})", "slow_label": f"{ma_type.upper()}({slow_p})",
            },
            "description":  (
                f"Deux moyennes mobiles : rapide {ma_type.upper()}({fast_p}) et lente {ma_type.upper()}({slow_p}). "
                f"<b>Golden cross</b> (rapide croise lente vers le haut) → achat. "
                f"<b>Death cross</b> (rapide croise lente vers le bas) → vente. "
                f"La MA lente filtre le bruit et représente la tendance de fond du marché."
            ),
        })

    elif strat == "macd":
        fast_p   = params.get("fast_period",   12)
        slow_p   = params.get("slow_period",   26)
        signal_p = params.get("signal_period",  9)
        result.update({
            "chart_type":   "oscillator",
            "display_name": f"MACD ({fast_p}/{slow_p}/{signal_p})",
            "indicators":   calc_macd(closes, fast_p, slow_p, signal_p),
            "description":  (
                f"MACD = EMA({fast_p}) − EMA({slow_p}). Ligne Signal = EMA({signal_p}) du MACD. "
                f"MACD croise Signal vers le haut → <b>achat</b>. Vers le bas → <b>vente</b>. "
                f"L'histogramme (barres) montre l'intensité du momentum : vert = haussier, rouge = baissier. "
                f"Divergence entre MACD et prix → signal d'alerte fort."
            ),
        })

    elif strat == "bollinger":
        period = params.get("bb_period", 20)
        std    = params.get("bb_std",    20) / 10.0
        result.update({
            "chart_type":   "overlay",
            "display_name": f"Bandes de Bollinger ({period}, ±{std}σ)",
            "indicators":   bollinger_bands(closes, period, std),
            "description":  (
                f"Enveloppe de ±{std} écarts-types autour d'une SMA({period}). "
                f"Prix touche la bande inférieure → <b>survendu</b> → achat potentiel. "
                f"Prix touche la bande supérieure → <b>suracheté</b> → vente potentielle. "
                f"<b>Squeeze</b> (bandes serrées) = faible volatilité → fort mouvement imminent."
            ),
        })

    elif strat == "stoch_rsi":
        rsi_p    = params.get("rsi_period",   14)
        stoch_p  = params.get("stoch_period", 14)
        smooth_k = params.get("smooth_k",      3)
        smooth_d = params.get("smooth_d",      3)
        data     = stochastic_rsi(closes, rsi_p, stoch_p, smooth_k, smooth_d)
        result.update({
            "chart_type":   "oscillator",
            "display_name": f"Stochastic RSI ({rsi_p}/{stoch_p})",
            "indicators":   {**data, "oversold": 20, "overbought": 80},
            "description":  (
                f"Stochastique appliqué au RSI : mesure la position du RSI dans sa plage historique ({stoch_p} périodes). "
                f"%K < 20 → RSI en zone de <b>survente</b> → achat. "
                f"%K > 80 → RSI en zone de <b>surachat</b> → vente. "
                f"Croisement %K/%D confirme le signal. Plus sensible que le RSI seul."
            ),
        })

    elif strat == "supertrend":
        atr_p = params.get("atr_period", 10)
        mult  = params.get("multiplier", 30) / 10.0
        result.update({
            "chart_type":   "overlay",
            "display_name": f"Supertrend (ATR {atr_p}, ×{mult})",
            "indicators":   calc_supertrend(highs, lows, closes, atr_p, mult),
            "description":  (
                f"Ligne dynamique basée sur l'ATR({atr_p}) × {mult}. "
                f"Ligne <b style='color:#2ecc71;'>verte</b> (sous le prix) → tendance haussière → position longue. "
                f"Ligne <b style='color:#e74c3c;'>rouge</b> (au-dessus du prix) → tendance baissière → en dehors. "
                f"Le croisement prix/ligne = retournement de tendance = signal. "
                f"Efficace en tendance forte, génère des faux signaux en marché latéral."
            ),
        })

    elif strat == "adx":
        adx_p   = params.get("adx_period",    14)
        adx_thr = params.get("adx_threshold", 25)
        di_thr  = params.get("di_threshold",  20)
        result.update({
            "chart_type":   "oscillator",
            "display_name": f"ADX ({adx_p})",
            "indicators":   {**calc_adx(highs, lows, closes, adx_p), "adx_threshold": adx_thr, "di_threshold": di_thr},
            "description":  (
                f"ADX mesure la <b>force</b> de la tendance (pas sa direction). "
                f"ADX > {adx_thr} → tendance suffisamment forte pour trader. "
                f"DI+ (vert) > DI− (rouge) ET ADX > {adx_thr} → <b>achat</b>. "
                f"DI− > DI+ ET ADX > {adx_thr} → <b>vente</b>. "
                f"ADX < 20 → marché sans tendance → signaux peu fiables."
            ),
        })

    elif strat == "ichimoku":
        tenkan_p   = params.get("tenkan_period",    9)
        kijun_p    = params.get("kijun_period",    26)
        senkou_b_p = params.get("senkou_b_period", 52)
        result.update({
            "chart_type":   "overlay",
            "display_name": f"Ichimoku ({tenkan_p}/{kijun_p}/{senkou_b_p})",
            "indicators":   calc_ichimoku(highs, lows, closes, tenkan_p, kijun_p, senkou_b_p),
            "description":  (
                f"Système complet à 5 composantes. "
                f"<b>Tenkan</b> ({tenkan_p}) = tendance courte. <b>Kijun</b> ({kijun_p}) = tendance longue. "
                f"Achat : Tenkan croise Kijun vers le haut ET prix au-dessus du nuage. "
                f"Le <b>nuage</b> (Senkou A/B) = zone de support/résistance dynamique. "
                f"Prix au-dessus du nuage → haussier. Dans le nuage → indécision."
            ),
        })

    elif strat == "vwap_zscore":
        period = params.get("period",      20)
        z_thr  = params.get("z_threshold", 20) / 10.0
        data   = calc_vwap(highs, lows, closes, volumes, period)
        result.update({
            "chart_type":   "oscillator",
            "display_name": f"VWAP Z-Score ({period})",
            "indicators":   {"zscore": data["zscore"], "z_threshold": z_thr},
            "description":  (
                f"Z-Score = (prix − VWAP) / écart-type sur {period} périodes. "
                f"Z < −{z_thr} → prix statistiquement trop bas → <b>achat</b> (retour à la normale). "
                f"Z > +{z_thr} → prix statistiquement trop haut → <b>vente</b>. "
                f"Le VWAP est le prix de référence des institutionnels. "
                f"En distribution normale, 95.4% des valeurs restent dans ±2σ."
            ),
        })

    elif strat == "linear_regression_channel":
        period  = params.get("period",  50)
        num_std = params.get("num_std", 20) / 10.0
        data    = calc_linreg(closes, period, num_std)
        result.update({
            "chart_type":   "overlay",
            "display_name": f"Canal de Régression Linéaire ({period}, ±{num_std}σ)",
            "indicators":   {"midline": data["midline"], "upper": data["upper"], "lower": data["lower"], "r2": data["r2"]},
            "description":  (
                f"Régression OLS sur {period} bougies glissantes. "
                f"Canal = droite de tendance ± {num_std} × écart-type des résidus. "
                f"Prix touche la bande inférieure → <b>achat</b> (sous-évalué). "
                f"Prix touche la bande supérieure → <b>vente</b> (surévalué). "
                f"R² proche de 1.0 → tendance forte et fiable. R² faible → signaux ignorés."
            ),
        })

    else:
        # Combo ou stratégie inconnue
        result.update({
            "chart_type":   None,
            "display_name": strat,
            "indicators":   {},
            "description":  "Mode combo : plusieurs stratégies votent ensemble pour réduire les faux signaux.",
        })

    return result


# ─── Watchlist ────────────────────────────────────────────────────────────────

@app.get("/api/watchlist")
async def list_watchlist():
    """Retourne la liste des cryptos surveillées par l'utilisateur."""
    return get_watchlist()


@app.post("/api/watchlist")
async def add_watchlist(body: dict):
    """Ajoute une crypto à la watchlist."""
    symbol    = body.get("symbol", "").strip()
    timeframe = body.get("timeframe", "1d")
    if not symbol:
        raise HTTPException(status_code=400, detail="Champ 'symbol' manquant")
    wid = add_to_watchlist(symbol, timeframe)
    return {"id": wid, "symbol": symbol}


@app.delete("/api/watchlist/{symbol:path}")
async def delete_watchlist(symbol: str):
    """Retire une crypto de la watchlist."""
    remove_from_watchlist(symbol)
    return {"ok": True}


# ─── User strategy configs ────────────────────────────────────────────────────

@app.get("/api/config/{symbol:path}")
async def list_user_configs(symbol: str):
    """Retourne les configs personnalisées de l'utilisateur pour un symbole."""
    return get_all_user_strategy_configs(symbol)


@app.post("/api/config/{symbol:path}/{strategy}")
async def save_user_config(symbol: str, strategy: str, body: dict):
    """Sauvegarde les paramètres personnalisés pour une stratégie + crypto."""
    params = body.get("params", {})
    sl_pct = float(body.get("sl_pct", 3.0))
    tp_pct = float(body.get("tp_pct", 6.0))
    save_user_strategy_config(symbol, strategy, params, sl_pct, tp_pct)
    return {"ok": True}


@app.delete("/api/config/{symbol:path}/{strategy}")
async def delete_user_config(symbol: str, strategy: str):
    """Supprime la config personnalisée (réinitialise aux paramètres optimaux)."""
    delete_user_strategy_config(symbol, strategy)
    return {"ok": True}


# ─── WebSocket : prix en temps réel ──────────────────────────────────────────

class ConnectionManager:
    """Gère les connexions WebSocket actives."""
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws) if hasattr(self.active, 'discard') else None
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, data: dict):
        disconnected = []
        for ws in self.active:
            try:
                await ws.send_json(data)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.disconnect(ws)


manager = ConnectionManager()


@app.websocket("/ws/prices")
async def websocket_prices(ws: WebSocket, symbol: str = "BTC/USDT"):
    """
    WebSocket pour les prix en temps réel.

    Le WebSocket permet au serveur d'envoyer des données au navigateur
    sans que le navigateur ait à demander (contrairement aux requêtes HTTP classiques).
    Parfait pour les prix qui changent en permanence.
    """
    await manager.connect(ws)
    try:
        while True:
            try:
                ticker = await fetch_ticker(symbol)
                await ws.send_json({"type": "ticker", "data": ticker})
            except Exception as e:
                await ws.send_json({"type": "error", "message": str(e)})
            await asyncio.sleep(5)  # Mise à jour toutes les 5 secondes
    except WebSocketDisconnect:
        manager.disconnect(ws)

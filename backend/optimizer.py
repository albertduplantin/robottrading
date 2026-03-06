"""
Optimiseur de Paramètres — Grid Search

Le grid search teste toutes les combinaisons de paramètres possibles
et retourne les meilleures selon le Sharpe ratio (rendement/risque).

⚠️ AVERTISSEMENT : Attention à l'over-fitting !
Des paramètres optimaux sur le passé ne garantissent pas
de bonnes performances futures. Utiliser comme GUIDE, pas comme oracle.

Bonne pratique : tester sur 70% des données, valider sur 30%.
"""
import asyncio
import itertools
from .backtester import run_backtest
from .strategies import get_strategy

# ─── Grilles de paramètres par stratégie ─────────────────────────────────────
# Valeurs choisies d'après la littérature académique et les backtests communautaires

# Grille rapide : 3 combinaisons classiques par stratégie → 21 tests au total
# Utilisée par optimize_all() pour le Guide Rapide (~15-20 secondes)
PARAM_GRIDS_FAST = {
    "rsi":          [
        {"rsi_period": 14, "oversold": 30, "overbought": 70},
        {"rsi_period": 14, "oversold": 25, "overbought": 75},
        {"rsi_period": 21, "oversold": 30, "overbought": 70},
    ],
    "ma_crossover": [
        {"fast_period":  9, "slow_period": 21, "ma_type": "EMA"},
        {"fast_period": 20, "slow_period": 50, "ma_type": "EMA"},
        {"fast_period": 12, "slow_period": 26, "ma_type": "SMA"},
    ],
    "macd":         [
        {"fast_period": 12, "slow_period": 26, "signal_period":  9, "histogram_threshold": 0},
        {"fast_period":  8, "slow_period": 21, "signal_period":  5, "histogram_threshold": 0},
        {"fast_period":  5, "slow_period": 13, "signal_period":  6, "histogram_threshold": 0},
    ],
    "bollinger":    [
        {"bb_period": 20, "bb_std": 20, "require_close": "Oui"},
        {"bb_period": 20, "bb_std": 25, "require_close": "Oui"},
        {"bb_period": 15, "bb_std": 20, "require_close": "Oui"},
    ],
    "stoch_rsi":    [
        {"rsi_period": 14, "stoch_period": 14, "smooth_k": 3, "smooth_d": 3, "oversold": 20, "overbought": 80},
        {"rsi_period": 14, "stoch_period": 14, "smooth_k": 1, "smooth_d": 3, "oversold": 20, "overbought": 80},
        {"rsi_period": 10, "stoch_period": 10, "smooth_k": 3, "smooth_d": 3, "oversold": 15, "overbought": 85},
    ],
    "supertrend":   [
        {"atr_period": 10, "multiplier": 30},
        {"atr_period":  7, "multiplier": 30},
        {"atr_period": 14, "multiplier": 25},
    ],
    "adx":          [
        {"adx_period": 14, "adx_threshold": 25, "di_threshold": 0},
        {"adx_period": 14, "adx_threshold": 20, "di_threshold": 5},
        {"adx_period": 21, "adx_threshold": 25, "di_threshold": 0},
    ],
    "ichimoku":     [
        {"tenkan_period": 9,  "kijun_period": 26, "senkou_b_period": 52, "require_cloud": 1},
        {"tenkan_period": 10, "kijun_period": 30, "senkou_b_period": 60, "require_cloud": 1},
        {"tenkan_period": 9,  "kijun_period": 26, "senkou_b_period": 52, "require_cloud": 0},
    ],
    "vwap_zscore":  [
        {"period": 20, "z_threshold": 20},
        {"period": 20, "z_threshold": 15},
        {"period": 30, "z_threshold": 20},
    ],
    "linreg":       [
        {"period": 50, "num_std": 20, "min_r2": 30},
        {"period": 30, "num_std": 20, "min_r2": 20},
        {"period": 50, "num_std": 15, "min_r2": 30},
    ],
}

# Grille complète : 87 combinaisons → utilisée pour l'optimiseur individuel
PARAM_GRIDS = {
    "rsi": [
        {"rsi_period": p, "oversold": ov, "overbought": ob}
        for p in [7, 10, 14, 21]
        for ov, ob in [(25, 75), (30, 70), (20, 80), (25, 70)]
    ],
    "ma_crossover": [
        {"fast_period": f, "slow_period": s, "ma_type": t}
        for f, s in [(9, 21), (10, 30), (20, 50), (5, 20), (12, 26)]
        for t in ["EMA", "SMA"]
    ],
    "macd": [
        {"fast_period": f, "slow_period": s, "signal_period": sig, "histogram_threshold": 0}
        for f, s, sig in [(8, 21, 5), (12, 26, 9), (5, 13, 6), (3, 10, 16)]
    ],
    "bollinger": [
        {"bb_period": p, "bb_std": std, "require_close": "Oui"}
        for p in [15, 20, 25]
        for std in [15, 20, 25]  # ÷10 dans la stratégie → 1.5, 2.0, 2.5
    ],
    "stoch_rsi": [
        {"rsi_period": rp, "stoch_period": sp, "smooth_k": k, "smooth_d": d,
         "oversold": ov, "overbought": ob}
        for rp, sp in [(14, 14), (10, 10), (14, 10)]
        for k, d in [(3, 3), (1, 3), (3, 5)]
        for ov, ob in [(20, 80), (15, 85)]
    ],
    "supertrend": [
        {"atr_period": p, "multiplier": m}
        for p in [7, 10, 14]
        for m in [20, 25, 30, 35]  # ÷10 → 2.0, 2.5, 3.0, 3.5
    ],
    "adx": [
        {"adx_period": p, "adx_threshold": t, "di_threshold": di}
        for p in [7, 14, 21]
        for t in [20, 25, 30]
        for di in [0, 5]
    ],
    "ichimoku": [
        {"tenkan_period": t, "kijun_period": k, "senkou_b_period": k * 2, "require_cloud": rc}
        for t, k in [(9, 26), (10, 30)]
        for rc in [0, 1]
    ],
    "vwap_zscore": [
        {"period": p, "z_threshold": z}
        for p in [10, 20, 30]
        for z in [15, 20, 25]
    ],
    "linreg": [
        {"period": p, "num_std": s, "min_r2": r}
        for p in [30, 50, 70]
        for s in [15, 20, 25]
        for r in [20, 30, 40]
    ],
}


def _run_grid_search(
    ohlcv: list,
    strategy_name: str,
    initial_capital: float,
    risk_per_trade: float,
    stop_loss_pct: float,
    take_profit_pct: float,
    top_n: int,
    param_grids: dict = None,
) -> list[dict]:
    """
    Version SYNCHRONE du grid search — à appeler via asyncio.to_thread()
    pour ne pas bloquer l'event loop uvicorn.
    param_grids : grille à utiliser (PARAM_GRIDS ou PARAM_GRIDS_FAST)
    """
    grids = param_grids if param_grids is not None else PARAM_GRIDS
    grid = grids.get(strategy_name)
    if not grid:
        return []

    results = []

    for params in grid:
        try:
            strategy = get_strategy(strategy_name, params)
            result = run_backtest(
                ohlcv=ohlcv,
                strategy=strategy,
                initial_capital=initial_capital,
                risk_per_trade=risk_per_trade,
                stop_loss_pct=stop_loss_pct,
                take_profit_pct=take_profit_pct,
            )
            m = result["metrics"]

            n_trades = m["total_trades"]
            if n_trades < 3:
                continue

            sharpe = m["sharpe_ratio"]
            total_return = m["total_return"]
            drawdown = m["max_drawdown"]
            win_rate = m["win_rate"]

            score = sharpe * 0.5 + (total_return / 100) * 0.3 - (drawdown / 100) * 0.2

            results.append({
                "params": params,
                "score": round(score, 4),
                "metrics": {
                    "sharpe_ratio": round(sharpe, 2),
                    "total_return": round(total_return, 2),
                    "max_drawdown": round(drawdown, 2),
                    "win_rate": round(win_rate, 1),
                    "total_trades": n_trades,
                },
                "explanation": _explain_result(params, strategy_name, m),
            })
        except Exception:
            continue

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_n]


async def optimize(
    ohlcv: list,
    strategy_name: str,
    initial_capital: float = 1000.0,
    risk_per_trade: float = 0.02,
    stop_loss_pct: float = 0.03,
    take_profit_pct: float = 0.06,
    top_n: int = 5,
) -> list[dict]:
    """
    Lance un grid search sur les paramètres d'une stratégie.
    Retourne les top_n meilleures combinaisons par Sharpe ratio.

    Exécuté dans un thread pool pour ne pas bloquer l'event loop async.
    """
    return await asyncio.to_thread(
        _run_grid_search,
        ohlcv, strategy_name, initial_capital,
        risk_per_trade, stop_loss_pct, take_profit_pct, top_n,
    )


async def optimize_all(
    ohlcv: list,
    initial_capital: float = 1000.0,
    risk_per_trade: float = 0.02,
    stop_loss_pct: float = 0.03,
    take_profit_pct: float = 0.06,
) -> dict:
    """
    Optimise TOUTES les stratégies sur les mêmes données OHLCV.
    Utilise PARAM_GRIDS_FAST (3 combos/stratégie = 21 tests) et les lance
    en parallèle via asyncio.gather → temps estimé : ~5-10 secondes.
    """
    strategies = ["rsi", "ma_crossover", "macd", "bollinger", "stoch_rsi", "supertrend", "adx",
                  "ichimoku", "vwap_zscore", "linreg"]

    # Lancer les 10 grids en parallèle dans des threads séparés
    tasks = [
        asyncio.to_thread(
            _run_grid_search,
            ohlcv, name, initial_capital,
            risk_per_trade, stop_loss_pct, take_profit_pct,
            1,                  # top_n = 1 (meilleur seulement)
            PARAM_GRIDS_FAST,   # grille rapide (3 combos)
        )
        for name in strategies
    ]
    all_results = await asyncio.gather(*tasks, return_exceptions=True)

    results = {}
    for name, res in zip(strategies, all_results):
        if isinstance(res, Exception) or not res:
            continue
        results[name] = res[0]
    return results


def _explain_result(params: dict, strategy_name: str, metrics: dict) -> str:
    """Génère une explication pédagogique du résultat d'optimisation."""
    lines = []

    if strategy_name == "rsi":
        lines.append(
            f"RSI période {params['rsi_period']} avec seuils {params['oversold']}/{params['overbought']}. "
        )
        if params["rsi_period"] <= 10:
            lines.append("Période courte : réactif mais plus de faux signaux. ")
        else:
            lines.append("Période longue : signaux rares mais plus fiables. ")

    elif strategy_name == "ma_crossover":
        lines.append(
            f"{params['ma_type']}({params['fast_period']}/{params['slow_period']}). "
        )

    elif strategy_name == "supertrend":
        mult = params["multiplier"] / 10
        lines.append(f"Supertrend ATR({params['atr_period']}) × {mult}. ")
        if mult >= 3.0:
            lines.append("Multiplicateur conservateur : moins de signaux, meilleure fiabilité. ")

    wr = metrics["win_rate"]
    ret = metrics["total_return"]
    dd = metrics["max_drawdown"]

    if wr >= 55:
        lines.append(f"Win rate élevé ({wr}%) : bon pour la confiance psychologique. ")
    if ret > 0:
        lines.append(f"Rentable sur cette période (+{ret}%). ")
    if dd <= 10:
        lines.append(f"Drawdown maîtrisé ({dd}% max). ")
    elif dd > 25:
        lines.append(f"⚠️ Drawdown important ({dd}% max) — risque élevé. ")

    return "".join(lines).strip()

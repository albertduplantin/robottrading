"""
Moteur de Backtest

Le backtesting consiste à tester une stratégie sur des données historiques
pour voir comment elle aurait performé dans le passé.

⚠️ Important : de bonnes performances passées ne garantissent PAS
de bonnes performances futures. Mais ça aide à comprendre et ajuster.

Corrections réalistes appliquées :
- Entrée au OPEN de la bougie suivante (pas au close du signal)
- Frais Binance : 0.1% par leg (0.2% aller-retour)
- Pas de ré-entrée possible le même jour qu'un SL/TP

Métriques calculées :
- Equity Curve : évolution du capital au fil du temps
- Win Rate     : % de trades gagnants
- Profit Factor: gains totaux / pertes totales (>1 = rentable)
- Max Drawdown : perte maximale depuis un pic (mesure le risque)
- Sharpe Ratio : rendement ajusté au risque (>1 = bon, >2 = excellent)
- Total Return : gain ou perte total en %
"""
import numpy as np
from .strategies.base import BaseStrategy

# Frais Binance Spot standard (0.1% par ordre, soit 0.2% aller-retour)
FEE_RATE = 0.001


def run_backtest(
    ohlcv: list,
    strategy: BaseStrategy,
    initial_capital: float = 1000.0,
    risk_per_trade: float = 0.02,  # 2% du capital risqué par trade
    stop_loss_pct: float = 0.03,   # Stop-loss à -3%
    take_profit_pct: float = 0.06, # Take-profit à +6%
) -> dict:
    """
    Lance un backtest et retourne les résultats complets.

    ohlcv            : données OHLCV [[timestamp, open, high, low, close, volume], ...]
    strategy         : instance de stratégie à tester
    initial_capital  : capital de départ en €/USDT
    risk_per_trade   : % du capital risqué par trade (ex: 0.02 = 2%)
    stop_loss_pct    : % de perte max accepté avant de couper (ex: 0.03 = -3%)
    take_profit_pct  : % de gain cible avant de prendre profit (ex: 0.06 = +6%)
    """
    if len(ohlcv) < 50:
        raise ValueError("Pas assez de données (minimum 50 bougies)")

    timestamps = [c[0] for c in ohlcv]
    opens      = [c[1] for c in ohlcv]
    highs      = [c[2] for c in ohlcv]
    lows       = [c[3] for c in ohlcv]
    closes     = [c[4] for c in ohlcv]
    volumes    = [c[5] for c in ohlcv]

    capital       = initial_capital
    position      = None        # None = pas de position ouverte
    pending       = None        # ("buy" | "sell", reason) — exécuté à l'open suivant
    equity_curve  = []
    trades        = []

    for i in range(50, len(closes)):
        ts            = timestamps[i]
        current_open  = opens[i]
        current_close = closes[i]
        current_high  = highs[i]
        current_low   = lows[i]

        # ── 1. Exécuter l'ordre en attente à l'ouverture de cette bougie ──────
        #    (le signal a été généré à la clôture de la bougie précédente)
        if pending is not None:
            pending_action, pending_reason = pending
            pending = None

            if pending_action == "buy" and position is None:
                entry_price = current_open
                risk_amount = capital * risk_per_trade
                stop_price  = entry_price * (1 - stop_loss_pct)
                qty         = risk_amount / (entry_price - stop_price)
                cost        = qty * entry_price * (1 + FEE_RATE)  # frais achat
                if cost <= capital:
                    capital -= cost
                    position = {
                        "entry_price": entry_price,
                        "quantity":    qty,
                        "entry_time":  ts,
                        "reason":      pending_reason,
                    }

            elif pending_action == "sell" and position is not None:
                exit_price = current_open
                qty        = position["quantity"]
                proceeds   = exit_price * qty * (1 - FEE_RATE)  # frais vente
                pnl        = proceeds - position["quantity"] * position["entry_price"] * (1 + FEE_RATE)
                capital   += proceeds
                trades.append(_make_trade(position, exit_price, ts, pnl, pending_reason))
                position = None

        # ── 2. Vérifier stop-loss / take-profit sur la bougie courante ────────
        sl_tp_triggered = False
        if position is not None:
            entry_price = position["entry_price"]
            qty         = position["quantity"]

            # Stop-loss déclenché
            if current_low <= entry_price * (1 - stop_loss_pct):
                exit_price = entry_price * (1 - stop_loss_pct)
                proceeds   = exit_price * qty * (1 - FEE_RATE)
                pnl        = proceeds - qty * entry_price * (1 + FEE_RATE)
                capital   += proceeds
                trades.append(_make_trade(
                    position, exit_price, ts, pnl,
                    f"Stop-loss -{stop_loss_pct*100:.1f}%"
                ))
                position        = None
                sl_tp_triggered = True

            # Take-profit déclenché (seulement si SL pas déjà triggé)
            elif current_high >= entry_price * (1 + take_profit_pct):
                exit_price = entry_price * (1 + take_profit_pct)
                proceeds   = exit_price * qty * (1 - FEE_RATE)
                pnl        = proceeds - qty * entry_price * (1 + FEE_RATE)
                capital   += proceeds
                trades.append(_make_trade(
                    position, exit_price, ts, pnl,
                    f"Take-profit +{take_profit_pct*100:.1f}%"
                ))
                position        = None
                sl_tp_triggered = True

        # ── 3. Générer le signal de la stratégie (sur données jusqu'à closes[i]) ──
        signal = strategy.generate_signal(
            closes[:i+1], highs[:i+1], lows[:i+1], volumes[:i+1]
        )

        # Enregistrer l'ordre pour exécution à l'OPEN de la PROCHAINE bougie
        # (pas de nouvel ordre si SL/TP vient de se déclencher ce même jour)
        if not sl_tp_triggered:
            if signal.action == "buy" and position is None:
                pending = ("buy", signal.reason)
            elif signal.action == "sell" and position is not None:
                pending = ("sell", signal.reason)

        # ── 4. Valeur totale du portefeuille ─────────────────────────────────
        portfolio_value = capital
        if position is not None:
            portfolio_value += position["quantity"] * current_close
        equity_curve.append({"time": ts, "value": round(portfolio_value, 2)})

    # Fermer la position ouverte à la fin (si elle existe)
    if position is not None:
        final_price = closes[-1]
        qty         = position["quantity"]
        proceeds    = final_price * qty * (1 - FEE_RATE)
        pnl         = proceeds - qty * position["entry_price"] * (1 + FEE_RATE)
        capital    += proceeds
        trades.append(_make_trade(
            position, final_price, timestamps[-1], pnl,
            "Fin du backtest — position fermée"
        ))

    metrics = _compute_metrics(trades, equity_curve, initial_capital)

    return {
        "equity_curve":    equity_curve,
        "trades":          trades,
        "metrics":         metrics,
        "strategy":        strategy.name,
        "params":          strategy.params,
        "initial_capital": initial_capital,
        "final_capital":   round(capital, 2),
    }


def _make_trade(position: dict, exit_price: float, exit_time: int,
                pnl: float, exit_reason: str) -> dict:
    """Construit un dict de trade depuis une position fermée."""
    entry_price = position["entry_price"]
    pnl_pct     = (exit_price - entry_price) / entry_price * 100
    return {
        "entry_time":    position["entry_time"],
        "exit_time":     exit_time,
        "entry_price":   entry_price,
        "exit_price":    exit_price,
        "quantity":      position["quantity"],
        "pnl":           round(pnl, 4),
        "pnl_pct":       round(pnl_pct, 2),
        "exit_reason":   exit_reason,
        "signal_reason": position.get("reason", ""),
    }


def _compute_metrics(trades: list, equity_curve: list, initial_capital: float) -> dict:
    """Calcule toutes les métriques de performance."""
    if not trades:
        return _empty_metrics()

    pnls    = [t["pnl"] for t in trades]
    winning = [p for p in pnls if p > 0]
    losing  = [p for p in pnls if p < 0]

    win_rate      = len(winning) / len(pnls) * 100 if pnls else 0
    total_gain    = sum(winning) if winning else 0
    total_loss    = abs(sum(losing)) if losing else 0
    profit_factor = total_gain / total_loss if total_loss > 0 else float("inf")

    values       = [e["value"] for e in equity_curve]
    max_drawdown = _calc_max_drawdown(values)
    sharpe       = _calc_sharpe(values)

    final_value  = values[-1] if values else initial_capital
    total_return = (final_value - initial_capital) / initial_capital * 100

    return {
        "total_trades":   len(trades),
        "winning_trades": len(winning),
        "losing_trades":  len(losing),
        "win_rate":       round(win_rate, 1),
        "profit_factor":  round(profit_factor, 2) if profit_factor != float("inf") else 999,
        "total_return":   round(total_return, 2),
        "max_drawdown":   round(max_drawdown, 2),
        "sharpe_ratio":   round(sharpe, 2),
        "avg_win":        round(sum(winning) / len(winning), 2) if winning else 0,
        "avg_loss":       round(sum(losing) / len(losing), 2) if losing else 0,
        "explanations": {
            "win_rate":      "Pourcentage de trades gagnants. >50% = stratégie rentable sur le nombre.",
            "profit_factor": "Gains totaux / Pertes totales. >1 = rentable. >2 = très bon.",
            "max_drawdown":  "La plus grande perte depuis un pic. Mesure le risque maximal subi.",
            "sharpe_ratio":  "Rendement par unité de risque. >1 = bon. >2 = excellent. <0 = mauvais.",
            "total_return":  "Gain ou perte total sur la période en % (frais Binance 0.1%/leg inclus).",
        },
    }


def _calc_max_drawdown(values: list) -> float:
    """Calcule le drawdown maximum en %."""
    if not values:
        return 0.0
    peak   = values[0]
    max_dd = 0.0
    for v in values:
        if v > peak:
            peak = v
        dd = (peak - v) / peak * 100
        if dd > max_dd:
            max_dd = dd
    return max_dd


def _calc_sharpe(values: list, risk_free_rate: float = 0.02) -> float:
    """Calcule le Sharpe Ratio annualisé (rendement / volatilité)."""
    if len(values) < 2:
        return 0.0
    returns    = [(values[i] - values[i-1]) / values[i-1] for i in range(1, len(values))]
    avg_return = np.mean(returns)
    std_return = np.std(returns)
    if std_return == 0:
        return 0.0
    return (avg_return - risk_free_rate / 252) / std_return * np.sqrt(252)


def _empty_metrics() -> dict:
    return {
        "total_trades": 0, "winning_trades": 0, "losing_trades": 0,
        "win_rate": 0, "profit_factor": 0, "total_return": 0,
        "max_drawdown": 0, "sharpe_ratio": 0, "avg_win": 0, "avg_loss": 0,
        "explanations": {},
    }

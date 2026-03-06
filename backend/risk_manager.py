"""
Gestionnaire de Risque

La gestion du risque est LA compétence la plus importante en trading.
Un bon trader ne cherche pas à avoir raison tout le temps,
il cherche à LIMITER LES PERTES quand il a tort.

Règle d'or : ne jamais risquer plus de 1-2% de son capital par trade.
Avec cette règle, même 10 pertes consécutives = seulement 10-20% de perte totale.
"""


def calculate_position_size(
    capital: float,
    risk_pct: float,
    entry_price: float,
    stop_loss_price: float,
) -> dict:
    """
    Calcule la taille optimale d'une position.

    La règle de base : on ne risque jamais plus de risk_pct% du capital.
    Si on place un stop-loss, on sait exactement combien on peut perdre.

    Formule :
    - Montant risqué = capital × risk_pct%
    - Risque par unité = entry_price - stop_loss_price
    - Quantité = Montant risqué / Risque par unité

    Exemple :
    - Capital = 1000€, risque = 2% → montant risqué = 20€
    - Entry à 50000, stop à 48500 → risque par unité = 1500€/BTC
    - Quantité = 20 / 1500 = 0.013 BTC

    capital          : capital total disponible
    risk_pct         : % du capital à risquer (ex: 2.0 pour 2%)
    entry_price      : prix d'entrée prévu
    stop_loss_price  : prix du stop-loss (coupera la perte si atteint)
    """
    if stop_loss_price >= entry_price:
        raise ValueError("Le stop-loss doit être EN-DESSOUS du prix d'entrée pour un achat.")
    if risk_pct <= 0 or risk_pct > 10:
        raise ValueError("Le risque par trade doit être entre 0.1% et 10%.")

    risk_amount = capital * (risk_pct / 100)         # Montant qu'on accepte de perdre
    risk_per_unit = entry_price - stop_loss_price    # Perte par unité si stop déclenché
    quantity = risk_amount / risk_per_unit           # Quantité à acheter
    total_cost = quantity * entry_price              # Coût total de la position
    cost_pct = total_cost / capital * 100            # % du capital utilisé

    return {
        "quantity": round(quantity, 8),
        "total_cost": round(total_cost, 2),
        "risk_amount": round(risk_amount, 2),
        "risk_pct": risk_pct,
        "cost_pct": round(cost_pct, 1),
        "risk_per_unit": round(risk_per_unit, 2),
        "explanation": (
            f"Pour un capital de {capital:.2f}€ avec un risque de {risk_pct}% : "
            f"tu peux perdre au maximum {risk_amount:.2f}€. "
            f"Avec un stop-loss à {stop_loss_price:.2f} (perte de {risk_per_unit:.2f}€/unité), "
            f"tu dois acheter {quantity:.6f} unités pour un coût total de {total_cost:.2f}€ "
            f"({cost_pct:.1f}% de ton capital)."
        )
    }


def calculate_stop_loss(entry_price: float, stop_pct: float) -> dict:
    """
    Calcule le prix de stop-loss.

    Le stop-loss est un ordre automatique qui coupe la position
    si le prix tombe trop bas, limitant ainsi les pertes.

    entry_price : prix d'entrée
    stop_pct    : % de perte maximum accepté (ex: 3.0 pour -3%)
    """
    stop_price = entry_price * (1 - stop_pct / 100)
    loss_per_unit = entry_price - stop_price

    return {
        "stop_price": round(stop_price, 6),
        "stop_pct": stop_pct,
        "loss_per_unit": round(loss_per_unit, 6),
        "explanation": (
            f"Stop-loss à {stop_price:.4f} ({stop_pct}% en-dessous de {entry_price:.4f}). "
            f"Si le prix descend jusqu'à {stop_price:.4f}, la position sera automatiquement "
            f"fermée pour limiter la perte."
        )
    }


def calculate_take_profit(entry_price: float, tp_pct: float) -> dict:
    """
    Calcule le prix de take-profit.

    Le take-profit est un ordre automatique qui ferme la position
    et encaisse le gain quand le prix atteint l'objectif.

    entry_price : prix d'entrée
    tp_pct      : % de gain cible (ex: 6.0 pour +6%)
    """
    tp_price = entry_price * (1 + tp_pct / 100)
    gain_per_unit = tp_price - entry_price

    return {
        "tp_price": round(tp_price, 6),
        "tp_pct": tp_pct,
        "gain_per_unit": round(gain_per_unit, 6),
        "explanation": (
            f"Take-profit à {tp_price:.4f} (+{tp_pct}% au-dessus de {entry_price:.4f}). "
            f"Si le prix monte jusqu'à {tp_price:.4f}, la position sera fermée "
            f"et le gain encaissé automatiquement."
        )
    }


def calculate_risk_reward(
    entry_price: float,
    stop_loss_price: float,
    take_profit_price: float,
) -> dict:
    """
    Calcule le ratio risque/rendement d'un trade.

    Le ratio risque/récompense compare combien on peut gagner
    vs combien on peut perdre. Un ratio de 1:2 signifie qu'on
    risque 1€ pour en gagner 2€.

    Règle : chercher toujours un ratio >= 1:2 (voire 1:3).
    """
    risk = entry_price - stop_loss_price
    reward = take_profit_price - entry_price

    if risk <= 0:
        raise ValueError("Le stop-loss doit être sous le prix d'entrée.")
    if reward <= 0:
        raise ValueError("Le take-profit doit être au-dessus du prix d'entrée.")

    ratio = reward / risk
    win_rate_breakeven = 1 / (1 + ratio) * 100  # Win rate minimum pour être rentable

    return {
        "risk": round(risk, 6),
        "reward": round(reward, 6),
        "ratio": round(ratio, 2),
        "win_rate_breakeven": round(win_rate_breakeven, 1),
        "is_good": ratio >= 2.0,
        "explanation": (
            f"Ratio risque/récompense : 1:{ratio:.1f}. "
            f"Tu risques {risk:.4f} pour potentiellement gagner {reward:.4f}. "
            f"Avec ce ratio, tu dois gagner au minimum {win_rate_breakeven:.1f}% "
            f"de tes trades pour être rentable. "
            + ("✅ Bon ratio !" if ratio >= 2.0 else "⚠️ Ratio faible — cherche un meilleur point d'entrée.")
        )
    }


def simulate_scenarios(
    capital: float,
    risk_pct: float,
    n_trades: int = 10,
    win_rates: list[float] = None,
) -> list[dict]:
    """
    Simule différents scénarios pour montrer l'impact de la gestion du risque.

    Montre ce que devient le capital après n_trades selon le taux de réussite,
    en supposant un ratio risque/récompense fixe de 1:2.
    """
    if win_rates is None:
        win_rates = [30, 40, 50, 60, 70]

    reward_pct = risk_pct * 2  # Ratio 1:2
    results = []

    for wr in win_rates:
        sim_capital = capital
        wins = round(n_trades * wr / 100)
        losses = n_trades - wins

        for _ in range(wins):
            sim_capital *= (1 + reward_pct / 100)
        for _ in range(losses):
            sim_capital *= (1 - risk_pct / 100)

        total_return = (sim_capital - capital) / capital * 100
        results.append({
            "win_rate": wr,
            "wins": wins,
            "losses": losses,
            "final_capital": round(sim_capital, 2),
            "total_return": round(total_return, 2),
            "is_profitable": sim_capital > capital,
        })

    return results

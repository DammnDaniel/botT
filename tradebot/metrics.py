"""Metricas honestas a partir de la curva de equity. Nada de 'cuanto gano' a
secas: Sharpe ajustado al riesgo, max drawdown y costes pagados, que es lo que
de verdad dice si una estrategia es viable."""
from __future__ import annotations

import math

from .portfolio import Portfolio

# Periodos por anio segun timeframe (cripto opera 24/7).
TIMEFRAME_PERIODS = {
    "1m": 525_600, "5m": 105_120, "15m": 35_040, "30m": 17_520,
    "1h": 8_760, "2h": 4_380, "4h": 2_190, "12h": 730, "1d": 365,
}


def compute_metrics(portfolio: Portfolio, timeframe: str) -> dict:
    eq = [e for _, e in portfolio.equity_curve]
    if len(eq) < 2:
        return {}

    ppy = TIMEFRAME_PERIODS.get(timeframe, 8_760)
    rets = [eq[i] / eq[i - 1] - 1 for i in range(1, len(eq)) if eq[i - 1] > 0]
    n = len(rets)
    mean = sum(rets) / n if n else 0.0
    var = sum((r - mean) ** 2 for r in rets) / (n - 1) if n > 1 else 0.0
    std = math.sqrt(var)
    sharpe = mean / std * math.sqrt(ppy) if std > 0 else 0.0

    total_return = eq[-1] / eq[0] - 1
    years = n / ppy if ppy else 0
    cagr = (eq[-1] / eq[0]) ** (1 / years) - 1 if years > 0 and eq[0] > 0 else 0.0

    peak = eq[0]
    max_dd = 0.0
    for v in eq:
        peak = max(peak, v)
        dd = (v - peak) / peak if peak > 0 else 0.0
        max_dd = min(max_dd, dd)

    return {
        "Equity inicial": round(eq[0], 2),
        "Equity final": round(eq[-1], 2),
        "Retorno total %": round(total_return * 100, 2),
        "CAGR %": round(cagr * 100, 2),
        "Sharpe (anualizado)": round(sharpe, 2),
        "Max drawdown %": round(max_dd * 100, 2),
        "N operaciones": portfolio.trades,
        "Comisiones pagadas": round(portfolio.commissions_paid, 2),
    }

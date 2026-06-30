"""Backtest MULTI-SIMBOLO por 'sleeves' independientes.

Reparte el capital entre N pares y corre la estrategia en cada uno por separado,
luego agrega las curvas de equity por timestamp (forward-fill).

IMPORTANTE: esto NO es una cartera con margen/caja compartidos ni rebalanceo
conjunto; son cestas independientes. Es honesto y util para ver diversificacion,
pero si necesitas restricciones de capital conjuntas, hace falta un motor de
cartera unificado (trabajo mayor, ver PLAN.md Fase 3).
"""
from __future__ import annotations

from .events import MarketEvent
from .validation import returns_from_equity, run_on_bars


def _aggregate_equity(curves: list[list[tuple[int, float]]]) -> list[tuple[int, float]]:
    """Suma las curvas de equity sobre la union de timestamps, con forward-fill
    (cada sleeve conserva su ultimo valor conocido entre sus marcas de tiempo)."""
    all_ts = sorted({ts for c in curves for ts, _ in c})
    idxs = [0] * len(curves)
    last = [c[0][1] if c else 0.0 for c in curves]
    combined = []
    for ts in all_ts:
        total = 0.0
        for k, c in enumerate(curves):
            while idxs[k] < len(c) and c[idxs[k]][0] <= ts:
                last[k] = c[idxs[k]][1]
                idxs[k] += 1
            total += last[k]
        combined.append((ts, total))
    return combined


def multi_symbol_backtest(
    symbol_bars: list[tuple[str, list[MarketEvent]]],
    strategy_factory,
    *,
    starting_cash: float = 10_000,
    cost_risk: dict | None = None,
) -> dict:
    """symbol_bars: lista de (symbol, bars). strategy_factory(symbol) -> Strategy.
    Devuelve los sleeves, la curva combinada y unas metricas agregadas."""
    if not symbol_bars:
        raise ValueError("symbol_bars vacio")
    cost_risk = dict(cost_risk or {})
    cost_risk.pop("starting_cash", None)  # el capital lo repartimos aqui

    alloc = starting_cash / len(symbol_bars)
    sleeves = []
    for symbol, bars in symbol_bars:
        pf = run_on_bars(bars, strategy_factory(symbol), starting_cash=alloc, **cost_risk)
        sleeves.append((symbol, pf))

    combined = _aggregate_equity([pf.equity_curve for _, pf in sleeves])
    eq = [e for _, e in combined]
    rets = returns_from_equity(combined)

    peak, max_dd = (eq[0] if eq else 0.0), 0.0
    for v in eq:
        peak = max(peak, v)
        if peak > 0:
            max_dd = min(max_dd, (v - peak) / peak)

    return {
        "sleeves": sleeves,
        "combined_equity": combined,
        "final_equity": eq[-1] if eq else 0.0,
        "total_return_pct": (eq[-1] / eq[0] - 1) * 100 if eq and eq[0] else 0.0,
        "max_drawdown_pct": max_dd * 100,
        "n_returns": len(rets),
    }

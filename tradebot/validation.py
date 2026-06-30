"""Validacion honesta: la pieza que separa 'jugar' de 'ir en serio'.

Implementa optimizacion de parametros y analisis WALK-FORWARD (entrenas en una
ventana, evaluas en la siguiente NUNCA vista). El objetivo NO es encontrar la
curva mas bonita, sino medir cuanto cae el rendimiento fuera de muestra, que es
la senal real de sobreajuste.

No toca la red ni el disco: opera sobre listas de MarketEvent en memoria.
"""
from __future__ import annotations

from itertools import product

from .engine import BacktestEngine
from .events import MarketEvent
from .execution.simulated import SimulatedExecution
from .feed import ListFeed
from .metrics import equity_returns, sharpe_per_period
from .portfolio import Portfolio
from .risk import RiskManager


def returns_from_equity(equity_curve: list[tuple[int, float]]) -> list[float]:
    # Delega en metrics.equity_returns, que trunca honestamente en quiebra en vez
    # de saltarse pasos en silencio.
    return equity_returns([e for _, e in equity_curve])


def run_on_bars(
    bars: list[MarketEvent],
    strategy,
    *,
    starting_cash: float = 10_000,
    taker_fee: float = 0.0026,
    slippage_bps: float = 5.0,
    max_gross_exposure: float = 1.0,
    min_order_notional: float = 10.0,
    max_drawdown_halt: float = 0.25,
) -> Portfolio:
    """Corre un backtest sobre 'bars' y devuelve el Portfolio resultante."""
    portfolio = Portfolio(starting_cash)
    execution = SimulatedExecution(taker_fee=taker_fee, slippage_bps=slippage_bps)
    risk = RiskManager(
        max_gross_exposure=max_gross_exposure,
        min_order_notional=min_order_notional,
        max_drawdown_halt=max_drawdown_halt,
    )
    BacktestEngine(ListFeed(bars), strategy, execution, portfolio, risk).run()
    return portfolio


def _grid(param_grid: dict) -> list[dict]:
    keys = list(param_grid)
    return [dict(zip(keys, combo)) for combo in product(*(param_grid[k] for k in keys))]


def optimize(bars, strategy_factory, param_grid, cost_risk=None) -> list[dict]:
    """Prueba todas las combinaciones del grid sobre 'bars'. Devuelve la lista de
    resultados ordenada por Sharpe por periodo (mejor primero)."""
    cost_risk = cost_risk or {}
    results = []
    for params in _grid(param_grid):
        try:
            strat = strategy_factory(**params)
        except Exception:
            continue  # combinacion invalida (p.ej. fast >= slow)
        pf = run_on_bars(bars, strat, **cost_risk)
        rets = returns_from_equity(pf.equity_curve)
        results.append({
            "params": params,
            "sharpe": sharpe_per_period(rets),
            "returns": rets,
            "trades": pf.trades,
        })
    results.sort(key=lambda r: r["sharpe"], reverse=True)
    return results


def walk_forward(
    bars,
    strategy_factory,
    param_grid,
    train_size: int,
    test_size: int,
    step: int | None = None,
    cost_risk=None,
) -> dict:
    """Ventana deslizante: en cada paso optimiza en 'train' y evalua el mejor en
    'test' (out-of-sample). Concatena los retornos OOS de todos los tramos."""
    step = step or test_size
    oos_returns: list[float] = []
    windows = []
    i = 0
    while i + train_size + test_size <= len(bars):
        train = bars[i : i + train_size]
        test = bars[i + train_size : i + train_size + test_size]

        ranked = optimize(train, strategy_factory, param_grid, cost_risk)
        if not ranked:
            i += step
            continue
        best = ranked[0]

        test_pf = run_on_bars(test, strategy_factory(**best["params"]), **(cost_risk or {}))
        test_rets = returns_from_equity(test_pf.equity_curve)
        oos_returns.extend(test_rets)

        windows.append({
            "start_index": i,
            "best_params": best["params"],
            "is_sharpe": best["sharpe"],
            "oos_sharpe": sharpe_per_period(test_rets),
            "n_trials": len(ranked),
        })
        i += step

    return {"oos_returns": oos_returns, "windows": windows}

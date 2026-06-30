"""Suite de regresion portable (sin red, sin ccxt, sin yaml).

Cubre el motor, el analizador, la validacion walk-forward, el realismo (Fase 3),
el live runner (Fase 4), el export fiscal FIFO (Fase 6) y las 6 correcciones de
la revision adversarial. Ejecutalo con:

    python tests/test_all.py

Sale con codigo !=0 si algo falla. No necesita pytest.
"""
from __future__ import annotations

import math
import os
import sys

# Hacer importable el paquete sin instalar nada.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tradebot.events import FillEvent, MarketEvent, OrderEvent, Side
from tradebot.engine import BacktestEngine
from tradebot.execution.simulated import SimulatedExecution
from tradebot.feed import DataFeed, ListFeed
from tradebot.portfolio import Portfolio
from tradebot.risk import RiskManager
from tradebot.strategy.ma_cross import MovingAverageCross
from tradebot.metrics import (
    _moments, compute_metrics, deflated_sharpe_ratio, equity_returns,
    probabilistic_sharpe_ratio, sharpe_per_period,
)
from tradebot import indicators as ind
from tradebot.analyzer import analyze_symbol, resample
from tradebot.alerts import Notifier
from tradebot.validation import optimize, run_on_bars, walk_forward
from tradebot.portfolio_backtest import multi_symbol_backtest
from tradebot.live_runner import LiveRunner, MockBarSource
from tradebot.tax_export import fifo_report, write_csv


def synth(symbol="BTC/EUR", n=2000, drift=0.0003, seed=0.0, vol=10.0):
    bars, price = [], 100.0 + seed
    for i in range(n):
        price = price * (1 + drift) + 3 * math.sin((i + seed) / 35.0) + 0.5 * math.sin((i + seed) / 6.0)
        o = price
        c = price * (1 + 0.002 * math.sin((i + seed) / 5.0))
        bars.append(MarketEvent(ts=i * 3_600_000, symbol=symbol, open=o,
                                high=max(o, c) * 1.003, low=min(o, c) * 0.997, close=c, volume=vol))
    return bars


def test_engine():
    bars = synth(n=1000)
    pf = run_on_bars(bars, MovingAverageCross(24, 72))
    assert len(pf.equity_curve) == len(bars)
    assert pf.trades > 0
    m = compute_metrics(pf, "1h")
    assert "Sharpe (anualizado)" in m


def test_indicators():
    assert ind.sma([1, 2, 3, 4], 2) == 3.5
    assert ind.rsi(list(range(1, 30)), 14) == 100.0
    assert ind.ema([2, 2, 2, 2], 2) == 2.0
    assert ind.sma([1, 2], 5) is None
    a = ind.adx([float(i) + 1 for i in range(80)], [float(i) for i in range(80)],
                [float(i) + 0.5 for i in range(80)], 14)
    assert a is not None and 0 <= a <= 100


def test_analyzer():
    snaps = [analyze_symbol(synth(s, n=600, drift=d, seed=sd))
             for s, d, sd in [("BTC/EUR", 0.004, 0), ("ETH/EUR", -0.003, 30)]]
    assert all(s is not None for s in snaps)
    assert all(k in snaps[0] for k in ("htf_trend", "regime", "adx", "sub_scores"))
    assert resample(synth(n=400), 4) and len(resample(synth(n=400), 4)) == 100
    assert Notifier(token=None, chat_id=None).send("x") is False  # dry-run


def test_validation():
    bars = synth(n=3000)
    factory = lambda fast, slow: MovingAverageCross(fast=fast, slow=slow)
    grid = {"fast": [12, 24], "slow": [72, 120]}
    ranked = optimize(bars, factory, grid)
    assert len(ranked) == 4 and ranked[0]["sharpe"] >= ranked[-1]["sharpe"]
    assert optimize(bars, factory, {"fast": [100], "slow": [50]}) == []  # invalidos fuera
    wf = walk_forward(bars, factory, grid, 1200, 600)
    assert len(wf["windows"]) >= 2 and wf["oos_returns"]
    psr = probabilistic_sharpe_ratio(wf["oos_returns"])
    dsr = deflated_sharpe_ratio(wf["oos_returns"], [r["sharpe"] for r in ranked])
    assert 0 <= dsr <= psr + 1e-9 <= 1.0 + 1e-9


def test_realism():
    # slippage por tamano
    bar = MarketEvent(0, "X/EUR", 100.0, 101, 99, 100.0, 100.0)
    ex = SimulatedExecution(taker_fee=0, slippage_bps=0, impact_coef=0.5)
    small = ex.execute(OrderEvent(0, "X/EUR", Side.BUY, 1.0), bar)
    big = ex.execute(OrderEvent(0, "X/EUR", Side.BUY, 50.0), bar)
    assert big.price > small.price > 100.0
    # multi-simbolo
    sb = [(s, synth(s, n=1000, drift=d, seed=sd))
          for s, d, sd in [("BTC/EUR", 0.002, 0), ("ETH/EUR", -0.001, 30)]]
    res = multi_symbol_backtest(sb, lambda sym: MovingAverageCross(24, 72), starting_cash=8000)
    assert abs(res["final_equity"] - sum(pf.equity_curve[-1][1] for _, pf in res["sleeves"])) < 1e-6


def test_live_runner():
    bars = synth(n=800)
    def run(chunk):
        pf = Portfolio(10000)
        r = LiveRunner(MockBarSource(bars, chunk), MovingAverageCross(24, 72),
                       SimulatedExecution(price_field="close"), pf, RiskManager(), "BTC/EUR")
        while r.step() > 0:
            pass
        return pf.equity_curve[-1][1]
    a, b, c = run(10_000), run(1), run(7)
    assert abs(a - b) < 1e-6 and abs(a - c) < 1e-6  # determinista al trocear


def test_tax_export():
    H = 3_600_000
    fills = [
        FillEvent(1 * H, "BTC/EUR", Side.BUY, 1.0, 100.0, 0.0),
        FillEvent(2 * H, "BTC/EUR", Side.BUY, 1.0, 200.0, 0.0),
        FillEvent(3 * H, "BTC/EUR", Side.SELL, 1.0, 300.0, 0.0),
    ]
    rep = fifo_report(fills)
    assert abs(rep["total_gain_eur"] - 200.0) < 1e-9  # FIFO: vende el lote @100


def test_fixes():
    # #1 ref_notional (sin look-ahead)
    bar = MarketEvent(0, "X/EUR", 100.0, 100, 100, 200.0, 1000.0)
    fill = SimulatedExecution(taker_fee=0, slippage_bps=0, impact_coef=1.0).execute(
        OrderEvent(0, "X/EUR", Side.BUY, 10.0, ref_notional=1000.0), bar)
    assert abs(fill.price - 200.0) < 1e-9
    # #2 vol-targeting sube y se topa
    r = RiskManager(target_volatility=2.0)
    assert r.build_order(0.5, 10000, 100, 0, "X", 0, volatility=1.0).quantity > 50.0
    assert abs(r.build_order(1.0, 10000, 100, 0, "X", 0, volatility=1.0).quantity - 100.0) < 1e-9
    # #3 momentos coherentes /n
    rets = [0.01, -0.02, 0.03, -0.01, 0.02]
    _, std, _, _ = _moments(rets)
    assert abs(std * std - sum((x - sum(rets) / len(rets)) ** 2 for x in rets) / len(rets)) < 1e-12
    # #4 quiebra
    assert equity_returns([100, 50, -10, 5, 8]) == [-0.5, -1.0]
    # #5/#6 FIFO desempate y epsilon
    rep = fifo_report([FillEvent(1000, "BTC/EUR", Side.SELL, 1.0, 30000.0, 0.0),
                       FillEvent(1000, "BTC/EUR", Side.BUY, 1.0, 25000.0, 0.0)])
    assert not rep["warnings"] and abs(rep["total_gain_eur"] - 5000.0) < 1e-6
    assert fifo_report([FillEvent(1, "BTC/EUR", Side.SELL, 5e-10, 100.0, 0.0)])["disposals"] == []


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASA  {t.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FALLA {t.__name__}: {exc!r}")
    print(f"\n{len(tests) - failed}/{len(tests)} tests OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

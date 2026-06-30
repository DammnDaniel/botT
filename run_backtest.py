"""Punto de entrada del backtest. Lee config.yaml, monta las piezas y corre.

Uso:
    python scripts/download_data.py   # 1) descarga datos
    python run_backtest.py            # 2) corre el backtest
"""
from __future__ import annotations

import os

import yaml

from tradebot.engine import BacktestEngine
from tradebot.execution.simulated import SimulatedExecution
from tradebot.feed import CSVHistoricFeed
from tradebot.metrics import compute_metrics
from tradebot.portfolio import Portfolio
from tradebot.risk import RiskManager
from tradebot.strategy.ma_cross import MovingAverageCross


def data_path(cfg: dict) -> str:
    sym = cfg["symbol"].replace("/", "-")
    return os.path.join("data", f'{cfg["exchange"]}_{sym}_{cfg["timeframe"]}.csv')


def main() -> None:
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    path = data_path(cfg)
    if not os.path.exists(path):
        raise SystemExit(
            f"No existe {path}.\nDescarga los datos primero:  python scripts/download_data.py"
        )

    feed = CSVHistoricFeed(path, cfg["symbol"])
    portfolio = Portfolio(cfg["starting_cash"])
    execution = SimulatedExecution(taker_fee=cfg["taker_fee"], slippage_bps=cfg["slippage_bps"])
    risk = RiskManager(
        max_gross_exposure=cfg["max_gross_exposure"],
        min_order_notional=cfg["min_order_notional"],
        max_drawdown_halt=cfg["max_drawdown_halt"],
    )
    s = cfg["strategy"]
    strategy = MovingAverageCross(fast=s["fast"], slow=s["slow"], allow_short=s.get("allow_short", False))

    engine = BacktestEngine(feed, strategy, execution, portfolio, risk)
    engine.run()

    metrics = compute_metrics(portfolio, cfg["timeframe"])
    print("\n=== Resultado del backtest ===")
    for k, v in metrics.items():
        print(f"{k:>22}: {v}")

    # Comparacion honesta: comprar y mantener el activo el mismo periodo.
    bars = feed.load()
    buy_hold = (bars[-1].close / bars[0].close - 1) * 100
    print(f'{"Buy & Hold %":>22}: {round(buy_hold, 2)}')

    print(
        "\nRecuerda: un buen backtest NO prueba que ganaras dinero en real.\n"
        "Siguiente paso serio: validacion walk-forward / out-of-sample. Lee el README.\n"
    )


if __name__ == "__main__":
    main()

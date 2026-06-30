"""Paper trading sobre datos EN VIVO (Fase 4).

Conecta a Kraken via ccxt para leer velas PUBLICAS (sin claves API) y simula la
operativa con SimulatedExecution. NO envia ninguna orden real ni mueve dinero.

  - Lee datos publicos -> hay trafico de red de SALIDA (solo lectura).
  - Usa fills al cierre (price_field="close") porque la vela ya cerro.
  - Persiste el estado en data/paper_state.json para sobrevivir reinicios.

Ejecutalo TU cuando quieras (este asistente no lo lanza para no tocar la red):
    python run_paper.py

Para dinero real NO uses esto: cambia el execution adapter a CcxtLiveExecution
(Fase 5) y pide confirmacion humana. Ver PLAN.md.
"""
from __future__ import annotations

import os
import time

import yaml

from tradebot.execution.simulated import SimulatedExecution
from tradebot.live_runner import CcxtBarSource, LiveRunner
from tradebot.portfolio import Portfolio
from tradebot.risk import RiskManager
from tradebot.strategy.ma_cross import MovingAverageCross

POLL_SECONDS = 60


def main() -> None:
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    symbol = cfg["symbol"]
    source = CcxtBarSource(cfg["exchange"], symbol, cfg["timeframe"], limit=300)
    portfolio = Portfolio(cfg["starting_cash"])
    execution = SimulatedExecution(
        taker_fee=cfg["taker_fee"], slippage_bps=cfg["slippage_bps"], price_field="close"
    )
    risk = RiskManager(
        max_gross_exposure=cfg["max_gross_exposure"],
        min_order_notional=cfg["min_order_notional"],
        max_drawdown_halt=cfg["max_drawdown_halt"],
    )
    s = cfg["strategy"]
    strategy = MovingAverageCross(fast=s["fast"], slow=s["slow"], allow_short=s.get("allow_short", False))

    os.makedirs("data", exist_ok=True)
    runner = LiveRunner(source, strategy, execution, portfolio, risk, symbol,
                        state_path=os.path.join("data", "paper_state.json"))

    print(f"Paper trading {symbol} {cfg['timeframe']} en {cfg['exchange']} (Ctrl+C para parar)\n")
    while True:
        n = runner.step()
        if n:
            eq = portfolio.equity_curve[-1][1]
            print(f"  +{n} velas | pos={portfolio.position:.6f} | equity={eq:.2f} | "
                  f"trades={portfolio.trades} | halt={runner.halted}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()

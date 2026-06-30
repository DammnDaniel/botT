"""Ejecucion simulada para backtest y paper trading.

Modela los dos costes que MAS matan estrategias en real:
  - Comision (taker fee) sobre el nominal.
  - Slippage: rellena a la apertura de la barra siguiente, desplazado en tu
    contra. AQUI es fijo (en puntos basicos); en la realidad escala con el
    tamano de la orden y la liquidez disponible (mejora futura).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..events import FillEvent, MarketEvent, OrderEvent, Side
from .base import ExecutionAdapter


@dataclass
class SimulatedExecution(ExecutionAdapter):
    taker_fee: float = 0.0026     # 0.26% tipico Kraken taker
    slippage_bps: float = 5.0     # 5 puntos basicos adversos por operacion

    def execute(self, order: OrderEvent, bar: MarketEvent) -> FillEvent:
        slip = self.slippage_bps / 10_000.0
        if order.side == Side.BUY:
            price = bar.open * (1 + slip)   # compras un poco mas caro
        else:
            price = bar.open * (1 - slip)   # vendes un poco mas barato
        commission = price * order.quantity * self.taker_fee
        return FillEvent(
            ts=bar.ts,
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            price=price,
            commission=commission,
        )

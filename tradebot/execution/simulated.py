"""Ejecucion simulada para backtest y paper trading.

Modela los costes que MAS matan estrategias en real:
  - Comision (taker fee) sobre el nominal.
  - Slippage base fijo (puntos basicos) + un termino de IMPACTO dependiente del
    tamano: cuanto mayor es tu orden respecto al volumen de la barra, mas mueves
    el precio en tu contra. Es un proxy lineal simple; en la realidad el impacto
    suele ser concavo (raiz cuadrada), pero la direccion (mas tamano = mas coste)
    es la correcta y es lo que limita la CAPACIDAD de una estrategia.

price_field:
  - "open"  -> backtest: la orden decidida al cierre de la barra i se rellena a la
               apertura de la barra i+1 (evita look-ahead).
  - "close" -> live/paper runner: la barra ya cerro y ejecutas al precio actual
               (~cierre de la barra recien cerrada).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..events import FillEvent, MarketEvent, OrderEvent, Side
from .base import ExecutionAdapter


@dataclass
class SimulatedExecution(ExecutionAdapter):
    taker_fee: float = 0.0026     # 0.26% tipico Kraken taker
    slippage_bps: float = 5.0     # 5 puntos basicos adversos por operacion
    impact_coef: float = 0.0      # impacto = impact_coef * (notional_orden / notional_barra)
    price_field: str = "open"     # "open" (backtest) | "close" (live/paper runner)

    def execute(self, order: OrderEvent, bar: MarketEvent) -> FillEvent:
        ref_price = getattr(bar, self.price_field)
        slip = self.slippage_bps / 10_000.0

        if self.impact_coef > 0:
            # Liquidez de referencia SIN look-ahead: la fija quien crea la orden
            # (notional de una barra ya cerrada). Solo si no viene, caemos al
            # notional de esta barra (correcto en live, donde la barra ya cerro).
            ref_notional = order.ref_notional
            if ref_notional is None:
                ref_notional = bar.volume * bar.close
            if ref_notional > 0:
                order_notional = order.quantity * ref_price
                slip += self.impact_coef * (order_notional / ref_notional)

        if order.side == Side.BUY:
            price = ref_price * (1 + slip)   # compras un poco mas caro
        else:
            price = ref_price * (1 - slip)   # vendes un poco mas barato

        commission = price * order.quantity * self.taker_fee
        return FillEvent(
            ts=bar.ts,
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            price=price,
            commission=commission,
        )

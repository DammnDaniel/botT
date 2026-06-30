"""Módulo de riesgo: convierte la exposición objetivo de la estrategia en una
orden dimensionada y aplica límites. Vive en el camino de la orden, así que los
MISMOS límites protegen el backtest, el papel y el real.
"""
from __future__ import annotations

from dataclasses import dataclass

from .events import OrderEvent, Side


@dataclass
class RiskManager:
    max_gross_exposure: float = 1.0   # 1.0 = invertir como mucho el 100% del capital
    min_order_notional: float = 10.0  # evita micro-órdenes / churn
    max_drawdown_halt: float = 0.25   # el motor corta la operativa por encima de esto

    def build_order(
        self,
        target: float,
        equity: float,
        price: float,
        position: float,
        symbol: str,
        ts: int,
    ) -> OrderEvent | None:
        """target en [-1, 1]. Devuelve la orden necesaria para alcanzar la
        exposición objetivo desde la posición actual, o None si no hace falta."""
        target = max(-1.0, min(1.0, target))
        desired_qty = (target * equity * self.max_gross_exposure) / price
        delta = desired_qty - position
        if abs(delta) * price < self.min_order_notional:
            return None
        side = Side.BUY if delta > 0 else Side.SELL
        return OrderEvent(ts=ts, symbol=symbol, side=side, quantity=abs(delta))

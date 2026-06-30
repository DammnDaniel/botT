"""Modulo de riesgo: convierte la exposicion objetivo de la estrategia en una
orden dimensionada y aplica limites. Vive en el camino de la orden, asi que los
MISMOS limites protegen el backtest, el papel y el real.

Fase 3: sizing opcional por VOLATILIDAD (volatility targeting). Si defines
'target_volatility' (% por barra) y el motor te pasa la volatilidad actual,
la exposicion se escala para apuntar a ese nivel de riesgo: menos tamano cuando
el mercado esta agitado, mas cuando esta tranquilo. La exposicion bruta NUNCA
supera 'max_gross_exposure' (tope duro: el escalado al alza solo acerca a ese
techo, no apalanca por encima).
"""
from __future__ import annotations

from dataclasses import dataclass

from .events import OrderEvent, Side


@dataclass
class RiskManager:
    max_gross_exposure: float = 1.0       # 1.0 = invertir como mucho el 100% del capital
    min_order_notional: float = 10.0      # evita micro-ordenes / churn
    max_drawdown_halt: float = 0.25       # el motor corta la operativa por encima de esto
    target_volatility: float | None = None  # % por barra; None = sizing fijo
    max_order_notional: float | None = None  # tope duro de nominal por orden (None = sin tope)

    def build_order(
        self,
        target: float,
        equity: float,
        price: float,
        position: float,
        symbol: str,
        ts: int,
        volatility: float | None = None,
    ) -> OrderEvent | None:
        """target en [-1, 1]. Devuelve la orden necesaria para alcanzar la
        exposicion objetivo desde la posicion actual, o None si no hace falta."""
        target = max(-1.0, min(1.0, target))

        scale = 1.0
        if self.target_volatility and volatility and volatility > 0:
            # Puede ser >1 (mercado tranquilo -> mas tamano) o <1 (agitado -> menos).
            scale = self.target_volatility / volatility

        # Exposicion bruta objetivo, con tope DURO en max_gross_exposure (sin
        # apalancar por encima del techo aunque el escalado por vol pida mas).
        cap = self.max_gross_exposure
        gross = max(-cap, min(cap, target * self.max_gross_exposure * scale))
        desired_qty = (gross * equity) / price
        delta = desired_qty - position
        notional = abs(delta) * price
        if notional < self.min_order_notional:
            return None

        # Tope duro de nominal por orden (recorta, no cancela).
        if self.max_order_notional is not None and notional > self.max_order_notional:
            delta = (self.max_order_notional / price) * (1 if delta > 0 else -1)

        side = Side.BUY if delta > 0 else Side.SELL
        return OrderEvent(ts=ts, symbol=symbol, side=side, quantity=abs(delta))

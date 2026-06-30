"""Estado de la cartera: caja, posición y curva de equity. Contabilidad simple
de una sola posición (long/flat o long/short). El margen/borrow del corto se
ignora (simplificación de esqueleto)."""
from __future__ import annotations

from .events import FillEvent, Side


class Portfolio:
    def __init__(self, starting_cash: float):
        self.cash = float(starting_cash)
        self.position = 0.0  # unidades del activo base (signo = dirección)
        self.commissions_paid = 0.0
        self.trades = 0
        self.equity_curve: list[tuple[int, float]] = []
        self.fills: list[FillEvent] = []

    def apply_fill(self, fill: FillEvent) -> None:
        notional = fill.quantity * fill.price
        if fill.side == Side.BUY:
            self.cash -= notional + fill.commission
            self.position += fill.quantity
        else:
            self.cash += notional - fill.commission
            self.position -= fill.quantity
        self.commissions_paid += fill.commission
        self.trades += 1
        self.fills.append(fill)

    def equity(self, price: float) -> float:
        return self.cash + self.position * price

    def record_equity(self, ts: int, equity: float) -> None:
        self.equity_curve.append((ts, equity))

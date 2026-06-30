"""Estrategia de ejemplo: cruce de medias moviles.

OJO: es un ejemplo DIDACTICO para validar el flujo completo, no una estrategia
con ventaja demostrada. El cruce de medias es de los patrones mas sobre-ajustados
y estudiados del mundo; no esperes que gane dinero por si solo.
"""
from __future__ import annotations

from ..events import MarketEvent
from .base import Strategy


class MovingAverageCross(Strategy):
    def __init__(self, fast: int = 24, slow: int = 72, allow_short: bool = False):
        if fast >= slow:
            raise ValueError("fast debe ser menor que slow")
        self.fast = fast
        self.slow = slow
        self.allow_short = allow_short

    def target(self, history: list[MarketEvent]) -> float:
        if len(history) < self.slow:
            return 0.0
        closes = [b.close for b in history]
        fast_ma = sum(closes[-self.fast:]) / self.fast
        slow_ma = sum(closes[-self.slow:]) / self.slow
        if fast_ma > slow_ma:
            return 1.0
        return -1.0 if self.allow_short else 0.0

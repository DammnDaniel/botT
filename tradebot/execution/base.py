"""El 'punto de swap' de toda la arquitectura.

Un unico interfaz de ejecucion con tres implementaciones posibles:
  - SimulatedExecution  -> backtest y paper trading (aplica costes a un precio).
  - CcxtLiveExecution   -> dinero real (envia la orden al exchange).

Promocionar a real = elegir la otra implementacion por config. Cero cambios en
estrategia, riesgo o cartera.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..events import FillEvent, MarketEvent, OrderEvent


class ExecutionAdapter(ABC):
    @abstractmethod
    def execute(self, order: OrderEvent, bar: MarketEvent) -> FillEvent:
        """Devuelve el FillEvent resultante de ejecutar 'order'.
        En backtest/papel se rellena contra 'bar'; en real, el adaptador envia
        la orden al exchange e ignora 'bar'."""
        ...

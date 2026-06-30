"""Interfaz de estrategia. Una estrategia SOLO mira datos y devuelve una
exposicion objetivo; nunca llama al broker ni conoce la cartera. Eso la hace
intercambiable y testeable, e identica en backtest/papel/real."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..events import MarketEvent


class Strategy(ABC):
    @abstractmethod
    def target(self, history: list[MarketEvent]) -> float:
        """Exposicion objetivo en [-1, 1] (+1 largo pleno, 0 fuera, -1 corto pleno).
        'history' contiene SOLO las barras hasta 'ahora' (sin futuro)."""
        ...

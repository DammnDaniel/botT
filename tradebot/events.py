"""Eventos tipados que circulan por el motor: MARKET -> SIGNAL -> ORDER -> FILL.

La estrategia razona con MarketEvent y emite intención (SignalEvent / exposición
objetivo); el riesgo produce OrderEvent; la ejecución devuelve FillEvent. Estos
mismos objetos se usan en backtest, en papel y en real: ahí está la paridad.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class MarketEvent:
    """Nueva barra de mercado (OHLCV). 'ts' en epoch milisegundos."""
    ts: int
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class SignalEvent:
    """Intención de la estrategia, agnóstica del broker."""
    ts: int
    symbol: str
    side: Side
    strength: float = 1.0  # 0..1


@dataclass
class OrderEvent:
    """Orden ya dimensionada por el módulo de riesgo."""
    ts: int
    symbol: str
    side: Side
    quantity: float


@dataclass
class FillEvent:
    """Ejecución real (o simulada): incluye el precio CON slippage y la comisión."""
    ts: int
    symbol: str
    side: Side
    quantity: float
    price: float
    commission: float

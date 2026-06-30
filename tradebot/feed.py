"""Capa de datos. El backtest lee de CSV; el modo real leería de un WebSocket,
pero AMBOS deben entregar MarketEvent idénticos para que la estrategia no note
la diferencia (paridad backtest <-> real en el origen de los datos).
"""
from __future__ import annotations

import csv
from abc import ABC, abstractmethod

from .events import MarketEvent


class DataFeed(ABC):
    @abstractmethod
    def load(self) -> list[MarketEvent]:
        ...


class CSVHistoricFeed(DataFeed):
    """Carga velas OHLCV desde el CSV generado por scripts/download_data.py."""

    def __init__(self, path: str, symbol: str):
        self.path = path
        self.symbol = symbol

    def load(self) -> list[MarketEvent]:
        bars: list[MarketEvent] = []
        with open(self.path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                bars.append(
                    MarketEvent(
                        ts=int(float(row["ts"])),
                        symbol=self.symbol,
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row["volume"]),
                    )
                )
        bars.sort(key=lambda b: b.ts)
        return bars


class ListFeed(DataFeed):
    """Envuelve una lista de MarketEvent ya cargada en memoria. Util para correr
    el motor sobre sub-ventanas (walk-forward) sin releer el CSV cada vez."""

    def __init__(self, bars: list[MarketEvent]):
        self._bars = bars

    def load(self) -> list[MarketEvent]:
        return self._bars

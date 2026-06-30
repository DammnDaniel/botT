"""Modo ANALIZADOR: recorre varios pares, calcula un snapshot de indicadores y
los rankea por un score heuristico TRANSPARENTE. No opera: produce un informe
para que decidas tu (apoyo a la decision, no recomendacion de compra).

Es, a proposito, el bot menos la ejecucion: reutiliza la misma capa de datos.
"""
from __future__ import annotations

from . import indicators as ind
from .events import MarketEvent
from .feed import CSVHistoricFeed


def analyze_symbol(
    bars: list[MarketEvent],
    fast: int = 24,
    slow: int = 72,
    rsi_period: int = 14,
    momentum_period: int = 24,
) -> dict | None:
    if not bars:
        return None
    closes = [b.close for b in bars]
    highs = [b.high for b in bars]
    lows = [b.low for b in bars]

    fast_ma = ind.sma(closes, fast)
    slow_ma = ind.sma(closes, slow)
    rsi_v = ind.rsi(closes, rsi_period)
    mom = ind.momentum_pct(closes, momentum_period)
    vol = ind.atr_pct(highs, lows, closes, rsi_period)
    if None in (fast_ma, slow_ma, rsi_v, mom, vol):
        return None

    trend_up = fast_ma > slow_ma

    # Score heuristico, sumando senales legibles (no es una bola de cristal):
    score = 1.0 if trend_up else -1.0          # tendencia
    score += max(-2.0, min(2.0, mom / 5.0))    # momentum (acotado)
    if rsi_v > 70:
        score -= 1.0                            # sobrecompra: cautela en largos
    elif rsi_v < 30:
        score += 0.5                            # sobreventa: posible rebote

    return {
        "symbol": bars[0].symbol,
        "price": closes[-1],
        "trend": "ALCISTA" if trend_up else "BAJISTA",
        "rsi": rsi_v,
        "momentum_pct": mom,
        "vol_pct": vol,
        "score": score,
    }


def scan(symbol_paths: list[tuple[str, str]], params: dict) -> list[dict]:
    """symbol_paths: lista de (symbol, ruta_csv). Devuelve snapshots rankeados."""
    rows = []
    for symbol, path in symbol_paths:
        bars = CSVHistoricFeed(path, symbol).load()
        snap = analyze_symbol(bars, **params)
        if snap:
            rows.append(snap)
    rows.sort(key=lambda r: r["score"], reverse=True)
    return rows

"""Modo ANALIZADOR: recorre varios pares, calcula un snapshot de indicadores y
los rankea por un score heuristico TRANSPARENTE. No opera: produce un informe
para que decidas tu (apoyo a la decision, no recomendacion de compra).

Es, a proposito, el bot menos la ejecucion: reutiliza la misma capa de datos.

Mejoras Fase 2:
  - Multi-timeframe sin descargas extra: resamplea la serie base a un timeframe
    superior y exige que la tendencia coincida (confluencia).
  - Deteccion de regimen con ADX (tendencia vs rango).
  - Mas indicadores: MACD, Bollinger %b, volatilidad.
  - Sub-scores expuestos para que el ranking sea auditable.
"""
from __future__ import annotations

from . import indicators as ind
from .events import MarketEvent
from .feed import CSVHistoricFeed


def resample(bars: list[MarketEvent], factor: int) -> list[MarketEvent]:
    """Agrupa cada 'factor' velas en una sola (OHLCV). Resamplea 1h->4h con
    factor=4, 1h->1d con factor=24, etc. Sin descargar datos nuevos."""
    if factor <= 1:
        return bars
    out = []
    for i in range(0, len(bars) - factor + 1, factor):
        g = bars[i : i + factor]
        out.append(MarketEvent(
            ts=g[0].ts,
            symbol=g[0].symbol,
            open=g[0].open,
            high=max(b.high for b in g),
            low=min(b.low for b in g),
            close=g[-1].close,
            volume=sum(b.volume for b in g),
        ))
    return out


def analyze_symbol(
    bars: list[MarketEvent],
    fast: int = 24,
    slow: int = 72,
    rsi_period: int = 14,
    momentum_period: int = 24,
    htf_factor: int = 4,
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
    macd_h = ind.macd_hist(closes)
    bb = ind.bollinger_pctb(closes)
    adx_v = ind.adx(highs, lows, closes, rsi_period)
    if None in (fast_ma, slow_ma, rsi_v, mom, vol, macd_h, bb, adx_v):
        return None

    trend_up = fast_ma > slow_ma

    # Timeframe superior por resampleo: tendencia de fondo.
    htf = resample(bars, htf_factor)
    htf_closes = [b.close for b in htf]
    htf_fast = ind.sma(htf_closes, fast)
    htf_slow = ind.sma(htf_closes, slow)
    htf_trend_up = (htf_fast is not None and htf_slow is not None and htf_fast > htf_slow)

    regime = "TENDENCIA" if adx_v >= 25 else ("RANGO" if adx_v < 20 else "MIXTO")

    # Sub-scores legibles (cada uno aporta al score final).
    sub = {
        "tendencia": 1.0 if trend_up else -1.0,
        "htf": 0.8 if (trend_up and htf_trend_up) else (-0.8 if (not trend_up and not htf_trend_up) else 0.0),
        "momentum": max(-2.0, min(2.0, mom / 5.0)),
        "macd": 0.5 if macd_h > 0 else -0.5,
        "rsi": (-1.0 if rsi_v > 70 else (0.5 if rsi_v < 30 else 0.0)),
    }
    score = sum(sub.values())

    return {
        "symbol": bars[0].symbol,
        "price": closes[-1],
        "trend": "ALCISTA" if trend_up else "BAJISTA",
        "htf_trend": "ALCISTA" if htf_trend_up else "BAJISTA",
        "regime": regime,
        "rsi": rsi_v,
        "momentum_pct": mom,
        "vol_pct": vol,
        "macd_hist": macd_h,
        "bb_pctb": bb,
        "adx": adx_v,
        "score": score,
        "sub_scores": sub,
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

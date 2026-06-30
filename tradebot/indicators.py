"""Indicadores tecnicos en Python puro (sin numpy). Funciones que operan sobre
listas y devuelven el ultimo valor, o None si no hay suficientes datos. Usadas
tanto por estrategias como por el analizador."""
from __future__ import annotations


def sma(values: list[float], n: int) -> float | None:
    """Media movil simple de las ultimas n muestras."""
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def rsi(closes: list[float], n: int = 14) -> float | None:
    """RSI (variante de medias simples sobre las ultimas n variaciones)."""
    if len(closes) < n + 1:
        return None
    gains = 0.0
    losses = 0.0
    for i in range(-n, 0):
        change = closes[i] - closes[i - 1]
        if change >= 0:
            gains += change
        else:
            losses -= change
    avg_gain = gains / n
    avg_loss = losses / n
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def momentum_pct(closes: list[float], n: int) -> float | None:
    """Variacion porcentual del precio sobre n barras."""
    if len(closes) < n + 1:
        return None
    past = closes[-n - 1]
    if past == 0:
        return None
    return (closes[-1] / past - 1.0) * 100.0


def atr_pct(highs: list[float], lows: list[float], closes: list[float], n: int = 14) -> float | None:
    """Volatilidad como ATR (Average True Range) en % del precio actual."""
    if len(closes) < n + 1:
        return None
    trs = []
    for i in range(-n, 0):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    atr = sum(trs) / n
    price = closes[-1]
    return (atr / price) * 100.0 if price else None

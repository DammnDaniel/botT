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


def _ema_series(values: list[float], n: int) -> list[float]:
    """Serie EMA sembrada con la SMA de las primeras n muestras."""
    if len(values) < n:
        return []
    k = 2.0 / (n + 1)
    e = sum(values[:n]) / n
    out = [e]
    for v in values[n:]:
        e = v * k + e * (1 - k)
        out.append(e)
    return out


def ema(values: list[float], n: int) -> float | None:
    """Media movil exponencial (ultimo valor)."""
    s = _ema_series(values, n)
    return s[-1] if s else None


def macd_hist(closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> float | None:
    """Histograma MACD (linea MACD - su senal). >0 momentum alcista."""
    ef = _ema_series(closes, fast)
    es = _ema_series(closes, slow)
    if not ef or not es:
        return None
    m = min(len(ef), len(es))
    macd_line = [ef[len(ef) - m + i] - es[len(es) - m + i] for i in range(m)]
    sig = _ema_series(macd_line, signal)
    if not sig:
        return None
    return macd_line[-1] - sig[-1]


def bollinger_pctb(closes: list[float], n: int = 20, k: float = 2.0) -> float | None:
    """%b de Bollinger: 0 = banda inferior, 1 = banda superior, 0.5 = media."""
    if len(closes) < n:
        return None
    window = closes[-n:]
    ma = sum(window) / n
    sd = (sum((c - ma) ** 2 for c in window) / n) ** 0.5
    upper, lower = ma + k * sd, ma - k * sd
    if upper == lower:
        return 0.5
    return (closes[-1] - lower) / (upper - lower)


def rolling_volatility(closes: list[float], n: int = 20) -> float | None:
    """Desviacion tipica de los retornos de las ultimas n barras, en %."""
    if len(closes) < n + 1:
        return None
    rets = [closes[i] / closes[i - 1] - 1 for i in range(len(closes) - n, len(closes))]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
    return (var ** 0.5) * 100.0


def adx(highs: list[float], lows: list[float], closes: list[float], n: int = 14) -> float | None:
    """ADX de Wilder (0-100). Mide FUERZA de tendencia, no direccion.
    >25 = tendencia clara; <20 = rango/lateral."""
    if len(closes) < 2 * n + 1:
        return None
    plus_dm, minus_dm, tr = [], [], []
    for i in range(1, len(closes)):
        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]
        plus_dm.append(up if (up > down and up > 0) else 0.0)
        minus_dm.append(down if (down > up and down > 0) else 0.0)
        tr.append(max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        ))

    def _wilder(vals: list[float]) -> list[float]:
        if len(vals) < n:
            return []
        s = sum(vals[:n])
        out = [s]
        for v in vals[n:]:
            s = s - s / n + v
            out.append(s)
        return out

    atr_s, pdm_s, mdm_s = _wilder(tr), _wilder(plus_dm), _wilder(minus_dm)
    if not atr_s:
        return None
    dx = []
    for a, p, m in zip(atr_s, pdm_s, mdm_s):
        if a == 0:
            dx.append(0.0)
            continue
        pdi, mdi = 100 * p / a, 100 * m / a
        denom = pdi + mdi
        dx.append(100 * abs(pdi - mdi) / denom if denom > 0 else 0.0)
    if len(dx) < n:
        return None
    adx_val = sum(dx[:n]) / n
    for v in dx[n:]:
        adx_val = (adx_val * (n - 1) + v) / n
    return adx_val

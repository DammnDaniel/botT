"""Metricas honestas a partir de la curva de equity. Nada de 'cuanto gano' a
secas: Sharpe ajustado al riesgo, max drawdown y costes pagados, que es lo que
de verdad dice si una estrategia es viable."""
from __future__ import annotations

import math
import statistics
from statistics import NormalDist

from .portfolio import Portfolio

# Periodos por anio segun timeframe (cripto opera 24/7).
TIMEFRAME_PERIODS = {
    "1m": 525_600, "5m": 105_120, "15m": 35_040, "30m": 17_520,
    "1h": 8_760, "2h": 4_380, "4h": 2_190, "12h": 730, "1d": 365,
}


def equity_returns(equity: list[float]) -> list[float]:
    """Retornos por barra desde la curva de equity. Maneja la QUIEBRA de forma
    honesta: si la equity toca <= 0, registra ese paso como -100% y trunca (una
    cuenta quebrada no sigue operando). NUNCA se salta pasos en silencio, que es
    lo que inflaria al alza el Sharpe."""
    rets: list[float] = []
    for i in range(1, len(equity)):
        prev = equity[i - 1]
        if prev <= 0:
            break  # ya quebrada en el paso anterior: no hay mas retornos validos
        rets.append(max(equity[i] / prev - 1.0, -1.0))  # no se pierde mas del 100%
        if equity[i] <= 0:
            break  # quiebra en esta barra (ya registrada como -100%)
    return rets


def compute_metrics(portfolio: Portfolio, timeframe: str) -> dict:
    eq = [e for _, e in portfolio.equity_curve]
    if len(eq) < 2:
        return {}

    ppy = TIMEFRAME_PERIODS.get(timeframe, 8_760)
    rets = equity_returns(eq)
    if not rets:
        return {}
    n = len(rets)
    mean = sum(rets) / n if n else 0.0
    var = sum((r - mean) ** 2 for r in rets) / (n - 1) if n > 1 else 0.0
    std = math.sqrt(var)
    sharpe = mean / std * math.sqrt(ppy) if std > 0 else 0.0

    total_return = eq[-1] / eq[0] - 1
    years = n / ppy if ppy else 0
    cagr = (eq[-1] / eq[0]) ** (1 / years) - 1 if years > 0 and eq[0] > 0 else 0.0

    peak = eq[0]
    max_dd = 0.0
    for v in eq:
        peak = max(peak, v)
        dd = (v - peak) / peak if peak > 0 else 0.0
        max_dd = min(max_dd, dd)

    return {
        "Equity inicial": round(eq[0], 2),
        "Equity final": round(eq[-1], 2),
        "Retorno total %": round(total_return * 100, 2),
        "CAGR %": round(cagr * 100, 2),
        "Sharpe (anualizado)": round(sharpe, 2),
        "Max drawdown %": round(max_dd * 100, 2),
        "N operaciones": portfolio.trades,
        "Comisiones pagadas": round(portfolio.commissions_paid, 2),
    }


# --- Sharpe deflactado (combate el sobreajuste por seleccion de pruebas) ---------
# Referencia: Bailey & Lopez de Prado, "The Deflated Sharpe Ratio" (2014).
# Todo se trabaja con Sharpe POR PERIODO (no anualizado) para que las formulas
# sean consistentes.

def _moments(returns: list[float]) -> tuple[float, float, float, float]:
    """Devuelve (media, desv_tipica, asimetria, curtosis_no_excesiva)."""
    n = len(returns)
    if n < 2:
        return 0.0, 0.0, 0.0, 3.0
    mean = sum(returns) / n
    # TODOS los momentos con el mismo estimador (divide por n) para que skew/kurt
    # sean los momentos muestrales estandar coherentes con SR_hat = mean/std, como
    # asumen las formulas de Bailey & Lopez de Prado.
    var = sum((r - mean) ** 2 for r in returns) / n
    std = math.sqrt(var)
    if std == 0:
        return mean, 0.0, 0.0, 3.0
    m3 = sum((r - mean) ** 3 for r in returns) / n
    m4 = sum((r - mean) ** 4 for r in returns) / n
    skew = m3 / std ** 3
    kurt = m4 / std ** 4  # curtosis no excesiva (normal = 3)
    return mean, std, skew, kurt


def sharpe_per_period(returns: list[float]) -> float:
    """Sharpe por periodo (media/desv). Sin anualizar."""
    mean, std, _, _ = _moments(returns)
    return mean / std if std > 0 else 0.0


def probabilistic_sharpe_ratio(returns: list[float], sr_benchmark: float = 0.0) -> float:
    """PSR: probabilidad de que el Sharpe verdadero supere 'sr_benchmark'
    (ambos por periodo), ajustando por asimetria y curtosis de los retornos."""
    n = len(returns)
    if n < 3:
        return 0.0
    mean, std, skew, kurt = _moments(returns)
    sr = mean / std if std > 0 else 0.0
    denom = 1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr * sr
    if denom <= 0:
        return 0.0
    z = (sr - sr_benchmark) * math.sqrt(n - 1) / math.sqrt(denom)
    return NormalDist().cdf(z)


def deflated_sharpe_ratio(returns: list[float], trial_sharpes: list[float]) -> float:
    """DSR: PSR contra el Sharpe esperado del MEJOR de N pruebas (todo por
    periodo). 'trial_sharpes' = Sharpes (por periodo) de TODAS las combinaciones
    de parametros probadas. Cuantas mas pruebas, mas alto el listón -> mas dificil
    que el mejor sea real."""
    n_trials = len(trial_sharpes)
    if n_trials < 2:
        return probabilistic_sharpe_ratio(returns, 0.0)
    var_sr = statistics.pvariance(trial_sharpes)
    if var_sr <= 0:
        return probabilistic_sharpe_ratio(returns, 0.0)
    z = NormalDist()
    gamma = 0.5772156649015329  # Euler-Mascheroni
    e = math.e
    # Sharpe esperado del maximo de N pruebas (aprox. de valores extremos).
    sr0 = math.sqrt(var_sr) * (
        (1 - gamma) * z.inv_cdf(1 - 1.0 / n_trials)
        + gamma * z.inv_cdf(1 - 1.0 / (n_trials * e))
    )
    return probabilistic_sharpe_ratio(returns, sr0)

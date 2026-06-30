"""Runner en vivo (Fase 4: paper trading).

Procesa barras CERRADAS de una fuente, una a una, replicando la logica del
backtest pero ejecutando de inmediato sobre la barra recien cerrada. En live NO
hay look-ahead: la vela ya cerro cuando actuas, asi que el fill se hace al precio
actual (~cierre), no a la apertura siguiente. Por eso en paper se usa
SimulatedExecution(price_field="close").

Fuentes:
  - MockBarSource  -> pruebas, sin red.
  - CcxtBarSource  -> datos reales via ccxt (import perezoso). Solo emite velas
                      cerradas. Lee datos PUBLICOS (sin claves); en paper no envia
                      ninguna orden real.

El paso a dinero real (Fase 5) es cambiar el execution adapter por
CcxtLiveExecution, NO este runner. Pide confirmacion humana antes (ver PLAN.md).
"""
from __future__ import annotations

import json
import os

from .events import MarketEvent
from .indicators import atr_pct


class MockBarSource:
    """Entrega barras precargadas en bloques de 'chunk'. Para pruebas."""

    def __init__(self, bars: list[MarketEvent], chunk: int = 1):
        self._bars = bars
        self._i = 0
        self._chunk = max(1, chunk)

    def poll_closed_bars(self) -> list[MarketEvent]:
        out = self._bars[self._i : self._i + self._chunk]
        self._i += len(out)
        return out


class CcxtBarSource:
    """Fuente real via ccxt. Descarta la vela en curso (solo cerradas). NO se usa
    en las pruebas: tocaria la red. Import de ccxt perezoso para que el modulo
    cargue sin ccxt instalado."""

    def __init__(self, exchange_id: str, symbol: str, timeframe: str, limit: int = 200):
        import ccxt  # perezoso

        self.ex = getattr(ccxt, exchange_id)({"enableRateLimit": True})
        self.symbol = symbol
        self.timeframe = timeframe
        self.limit = limit
        self._last_ts: int | None = None

    def poll_closed_bars(self) -> list[MarketEvent]:
        raw = self.ex.fetch_ohlcv(self.symbol, self.timeframe, limit=self.limit)
        if len(raw) < 2:
            return []
        closed = raw[:-1]  # la ultima puede estar en curso
        out = []
        for ts, o, h, low, c, v in closed:
            if self._last_ts is None or ts > self._last_ts:
                out.append(MarketEvent(ts=ts, symbol=self.symbol, open=o, high=h,
                                       low=low, close=c, volume=v))
        if out:
            self._last_ts = out[-1].ts
        return out


class LiveRunner:
    def __init__(self, source, strategy, execution, portfolio, risk, symbol,
                 state_path: str | None = None, max_history: int = 3000):
        self.source = source
        self.strategy = strategy
        self.execution = execution
        self.portfolio = portfolio
        self.risk = risk
        self.symbol = symbol
        self.state_path = state_path
        self.max_history = max_history
        self.history: list[MarketEvent] = []
        self.halted = False
        self._peak = portfolio.equity(0.0)  # = cash al inicio (posicion 0)
        if state_path and os.path.exists(state_path):
            self._load_state()

    def step(self) -> int:
        """Procesa todas las barras nuevas disponibles. Devuelve cuantas proceso."""
        new_bars = self.source.poll_closed_bars()
        for bar in new_bars:
            self._process_bar(bar)
        if new_bars and self.state_path:
            self._save_state()
        return len(new_bars)

    def _process_bar(self, bar: MarketEvent) -> None:
        self.history.append(bar)
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history :]

        equity = self.portfolio.equity(bar.close)
        self.portfolio.record_equity(bar.ts, equity)

        self._peak = max(self._peak, equity)
        dd = (self._peak - equity) / self._peak if self._peak > 0 else 0.0
        if dd >= self.risk.max_drawdown_halt:
            self.halted = True

        target = 0.0 if self.halted else self.strategy.target(self.history)

        volatility = None
        if getattr(self.risk, "target_volatility", None):
            volatility = atr_pct(
                [b.high for b in self.history],
                [b.low for b in self.history],
                [b.close for b in self.history],
                14,
            )

        order = self.risk.build_order(
            target, equity, bar.close, self.portfolio.position, self.symbol, bar.ts,
            volatility=volatility,
        )
        if order is not None:
            # La barra ya cerro, asi que su notional es liquidez legitima (sin futuro).
            order.ref_notional = bar.close * bar.volume
            fill = self.execution.execute(order, bar)  # price_field="close" en paper/live
            self.portfolio.apply_fill(fill)

    # --- Persistencia de estado (sobrevive reinicios) ---
    # Nota: NO persiste el historial de barras; tras reiniciar hay que recargar
    # historia (la fuente la vuelve a pedir) antes de que la estrategia "caliente".
    def _save_state(self) -> None:
        state = {
            "cash": self.portfolio.cash,
            "position": self.portfolio.position,
            "trades": self.portfolio.trades,
            "commissions_paid": self.portfolio.commissions_paid,
            "halted": self.halted,
            "peak": self._peak,
            "last_ts": self.history[-1].ts if self.history else None,
        }
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, self.state_path)  # escritura atomica

    def _load_state(self) -> None:
        with open(self.state_path, encoding="utf-8") as f:
            s = json.load(f)
        self.portfolio.cash = s["cash"]
        self.portfolio.position = s["position"]
        self.portfolio.trades = s["trades"]
        self.portfolio.commissions_paid = s["commissions_paid"]
        self.halted = s.get("halted", False)
        self._peak = s.get("peak", self.portfolio.cash)

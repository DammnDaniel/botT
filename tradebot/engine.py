"""Motor de backtest orientado a eventos.

Garantías de correccion (lo que separa esto de un backtest tramposo):
  1. SIN LOOK-AHEAD: la estrategia decide en la barra i usando solo datos hasta
     el cierre de i (bars[:i+1]).
  2. EJECUCION REALISTA: la orden decidida al cierre de i se rellena a la
     APERTURA de la barra i+1 (no puedes operar al mismo precio que usaste para
     decidir). Con slippage y comisiones a cargo del adaptador de ejecución.
  3. RIESGO EN EL CAMINO: todo pasa por el RiskManager y por el cortacircuitos
     de drawdown.

Pasar a papel/real = cambiar 'feed' (CSV -> WebSocket) y 'execution'
(SimulatedExecution -> CcxtLiveExecution). El resto del codigo no se toca.
"""
from __future__ import annotations

from .feed import DataFeed
from .portfolio import Portfolio
from .risk import RiskManager


class BacktestEngine:
    def __init__(self, feed: DataFeed, strategy, execution, portfolio: Portfolio, risk: RiskManager):
        self.feed = feed
        self.strategy = strategy
        self.execution = execution
        self.portfolio = portfolio
        self.risk = risk
        self.halted = False

    def run(self) -> Portfolio:
        bars = self.feed.load()
        if not bars:
            raise RuntimeError(
                "No hay datos. Ejecuta primero: python scripts/download_data.py"
            )

        pending = None  # orden decidida en la barra anterior, pendiente de ejecutar
        peak = self.portfolio.equity(bars[0].open)

        for i, bar in enumerate(bars):
            # 1) Rellenar la orden pendiente a la APERTURA de esta barra
            if pending is not None:
                fill = self.execution.execute(pending, bar)
                self.portfolio.apply_fill(fill)
                pending = None

            # 2) Valorar a cierre y registrar la curva de equity
            equity = self.portfolio.equity(bar.close)
            self.portfolio.record_equity(bar.ts, equity)

            # 3) Cortacircuitos por drawdown (una via en este esqueleto)
            peak = max(peak, equity)
            drawdown = (peak - equity) / peak if peak > 0 else 0.0
            if drawdown >= self.risk.max_drawdown_halt:
                self.halted = True

            # 4) Decision con datos SOLO hasta el cierre de esta barra
            target = 0.0 if self.halted else self.strategy.target(bars[: i + 1])

            # 5) Dimensionar la orden para la APERTURA de la barra siguiente
            pending = self.risk.build_order(
                target, equity, bar.close, self.portfolio.position, bar.symbol, bar.ts
            )

        return self.portfolio

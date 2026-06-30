"""Adaptador de ejecucion REAL (stub).

Esta es la unica pieza que cambias para pasar de papel a dinero real. Cuando lo
implementes:
  1. Crea el cliente ccxt con tus claves API de un exchange con licencia MiCA
     (Kraken, Coinbase...). NO Binance para residentes en la UE/Espana.
  2. Envia la orden con create_order (market/limit).
  3. Sondea/escucha hasta el fill y devuelve un FillEvent con el precio y la
     comision REALES que reporta el exchange.
  4. Anade idempotencia (clientOrderId) y reconciliacion al arrancar.

Se deja sin implementar a proposito: enchufar dinero real es una decision
deliberada, no un detalle.
"""
from __future__ import annotations

from ..events import FillEvent, MarketEvent, OrderEvent
from .base import ExecutionAdapter


class CcxtLiveExecution(ExecutionAdapter):
    def __init__(self, exchange_id: str, api_key: str, secret: str, dry_run: bool = True):
        self.exchange_id = exchange_id
        self.api_key = api_key
        self.secret = secret
        self.dry_run = dry_run
        # import ccxt; self.client = getattr(ccxt, exchange_id)({...})

    def execute(self, order: OrderEvent, bar: MarketEvent) -> FillEvent:
        raise NotImplementedError(
            "Ejecucion real no implementada. Implementa create_order + lectura del "
            "fill antes de operar con dinero de verdad. Empieza por dry_run=True."
        )

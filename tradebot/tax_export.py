"""Export fiscal FIFO (Fase 6 parcial) para residentes en Espana.

Toma una lista de fills (operaciones ejecutadas) y empareja ventas con compras
por FIFO (primero en entrar, primero en salir), que es el metodo que aplica
Hacienda para activos homogeneos y cripto. Calcula coste, ingreso y ganancia/
perdida por cada disposicion.

Supuestos / limitaciones (IMPORTANTE):
  - Asume que la divisa de cotizacion es EUR (pares tipo BTC/EUR). Para swaps
    cripto-cripto habria que valorar cada pata en EUR al momento del trade; eso
    NO lo cubre este modulo todavia.
  - Las comisiones se imputan al coste (compras) y restan del ingreso (ventas).
  - NO es asesoramiento fiscal. Recuerda: cada swap tributa, y existe el Modelo
    721 si tienes >50.000 EUR en cripto custodiada fuera de Espana. Confirma con
    un asesor.
"""
from __future__ import annotations

import csv
import datetime
from collections import defaultdict, deque

from .events import Side

# Umbral unico de "polvo" (cantidades despreciables) para todo el emparejamiento.
EPS = 1e-9


def _iso(ts_ms: int | None) -> str:
    if ts_ms is None:
        return ""
    return datetime.datetime.fromtimestamp(ts_ms / 1000, tz=datetime.timezone.utc).isoformat()


def fifo_report(fills) -> dict:
    """fills: objetos con .ts (epoch ms), .symbol ('BASE/EUR'), .side (Side),
    .quantity, .price, .commission. Devuelve disposiciones, total y avisos."""
    lots: dict[str, deque] = defaultdict(deque)  # asset -> deque([qty, coste_unit_eur, ts])
    disposals = []
    warnings = []

    # Desempate determinista: a igual timestamp, las COMPRAS se procesan antes que
    # las VENTAS, para que FIFO empareje bien y no genere ventas "sin compra previa".
    for f in sorted(fills, key=lambda x: (x.ts, 0 if x.side == Side.BUY else 1)):
        asset = f.symbol.split("/")[0]
        qty = f.quantity
        if qty <= 0:
            continue
        per_unit_comm = f.commission / qty

        if f.side == Side.BUY:
            cost_per_unit = f.price + per_unit_comm  # la comision encarece el coste
            lots[asset].append([qty, cost_per_unit, f.ts])
        else:  # SELL
            proceeds_per_unit = f.price - per_unit_comm  # la comision reduce el ingreso
            remaining = qty
            while remaining > EPS and lots[asset]:
                lot = lots[asset][0]
                take = min(remaining, lot[0])
                cost = take * lot[1]
                proceeds = take * proceeds_per_unit
                disposals.append({
                    "asset": asset,
                    "ts_acquired": lot[2],
                    "ts_disposed": f.ts,
                    "quantity": take,
                    "cost_eur": cost,
                    "proceeds_eur": proceeds,
                    "gain_eur": proceeds - cost,
                })
                lot[0] -= take
                remaining -= take
                if lot[0] <= EPS:
                    lots[asset].popleft()
            if remaining > EPS:
                warnings.append(
                    f"Venta de {asset} sin compra previa suficiente ({remaining:.8f} uds). "
                    f"Posicion corta? Revisa manualmente."
                )
                disposals.append({
                    "asset": asset,
                    "ts_acquired": None,
                    "ts_disposed": f.ts,
                    "quantity": remaining,
                    "cost_eur": 0.0,
                    "proceeds_eur": remaining * proceeds_per_unit,
                    "gain_eur": remaining * proceeds_per_unit,
                })

    total_gain = sum(d["gain_eur"] for d in disposals)
    return {"disposals": disposals, "total_gain_eur": total_gain, "warnings": warnings}


def write_csv(report: dict, path: str) -> str:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([
            "asset", "fecha_adquisicion", "fecha_disposicion", "cantidad",
            "coste_eur", "ingreso_eur", "ganancia_eur",
        ])
        for d in report["disposals"]:
            w.writerow([
                d["asset"], _iso(d["ts_acquired"]), _iso(d["ts_disposed"]),
                f'{d["quantity"]:.10f}', f'{d["cost_eur"]:.2f}',
                f'{d["proceeds_eur"]:.2f}', f'{d["gain_eur"]:.2f}',
            ])
    return path


def export_from_portfolio(portfolio, path: str) -> dict:
    """Atajo: genera el informe FIFO desde portfolio.fills y lo escribe a CSV."""
    report = fifo_report(portfolio.fills)
    write_csv(report, path)
    return report

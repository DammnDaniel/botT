"""Punto de entrada del ANALIZADOR (modo sin operar).

Uso:
    python scripts/download_data.py --all   # descarga todos los scan_symbols
    python analyze.py                        # informe rankeado en consola
    python analyze.py --json                 # ademas escribe data/report_<ts>.json
    python analyze.py --alert --top 3        # avisa del top-N (dry-run sin token)
"""
from __future__ import annotations

import argparse
import json
import os
import time

import yaml

from tradebot.alerts import Notifier
from tradebot.analyzer import scan


def data_path(exchange: str, symbol: str, timeframe: str) -> str:
    sym = symbol.replace("/", "-")
    return os.path.join("data", f"{exchange}_{sym}_{timeframe}.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true", help="escribe el informe en data/report_<ts>.json")
    ap.add_argument("--alert", action="store_true", help="envia/imprime alerta del top-N")
    ap.add_argument("--top", type=int, default=3, help="cuantos pares incluir en la alerta")
    args = ap.parse_args()

    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    exchange = cfg["exchange"]
    timeframe = cfg["timeframe"]
    symbols = cfg.get("scan_symbols", [cfg["symbol"]])
    sc = cfg.get("scanner", {})
    params = {
        "fast": sc.get("fast", 24),
        "slow": sc.get("slow", 72),
        "rsi_period": sc.get("rsi_period", 14),
        "momentum_period": sc.get("momentum_period", 24),
        "htf_factor": sc.get("htf_factor", 4),
    }

    pairs, missing = [], []
    for s in symbols:
        p = data_path(exchange, s, timeframe)
        if os.path.exists(p):
            pairs.append((s, p))
        else:
            missing.append(s)

    if missing:
        print("Faltan datos para:", ", ".join(missing))
        print("Descargalos con:  python scripts/download_data.py --all\n")
    if not pairs:
        raise SystemExit("No hay datos. Ejecuta: python scripts/download_data.py --all")

    rows = scan(pairs, params)

    print("\n=== Analizador (apoyo a la decision, NO recomendacion de compra) ===\n")
    hdr = (
        f'{"Simbolo":<10}{"Precio":>13}{"Tend":>8}{"TF-sup":>8}{"Regimen":>11}'
        f'{"RSI":>7}{"Mom%":>9}{"ADX":>7}{"Score":>8}'
    )
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(
            f'{r["symbol"]:<10}{r["price"]:>13.2f}{r["trend"][:7]:>8}{r["htf_trend"][:7]:>8}'
            f'{r["regime"]:>11}{r["rsi"]:>7.1f}{r["momentum_pct"]:>9.2f}{r["adx"]:>7.1f}{r["score"]:>8.2f}'
        )

    print(
        "\nMayor score = confluencia de tendencia (base + TF superior) y momentum, "
        "penalizando sobrecompra.\nHeuristica transparente, no prediccion. Decides tu.\n"
    )

    if args.json:
        os.makedirs("data", exist_ok=True)
        out = os.path.join("data", f"report_{int(time.time())}.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"timeframe": timeframe, "exchange": exchange, "rows": rows}, f, indent=2)
        print(f"Informe JSON escrito en {out}\n")

    if args.alert:
        top = rows[: args.top]
        lines = [f'{r["symbol"]} score={r["score"]:.2f} {r["trend"]}/{r["regime"]} RSI={r["rsi"]:.0f}'
                 for r in top]
        Notifier().send("tradebot top-%d:\n%s" % (args.top, "\n".join(lines)))


if __name__ == "__main__":
    main()

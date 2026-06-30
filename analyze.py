"""Punto de entrada del ANALIZADOR (modo sin operar).

Uso:
    python scripts/download_data.py --all   # descarga todos los scan_symbols
    python analyze.py                        # imprime el informe rankeado
"""
from __future__ import annotations

import os

import yaml

from tradebot.analyzer import scan


def data_path(exchange: str, symbol: str, timeframe: str) -> str:
    sym = symbol.replace("/", "-")
    return os.path.join("data", f"{exchange}_{sym}_{timeframe}.csv")


def main() -> None:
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
        f'{"Simbolo":<10}{"Precio":>13}{"Tendencia":>11}'
        f'{"RSI":>7}{"Mom%":>9}{"Vol%":>8}{"Score":>8}'
    )
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(
            f'{r["symbol"]:<10}{r["price"]:>13.2f}{r["trend"]:>11}'
            f'{r["rsi"]:>7.1f}{r["momentum_pct"]:>9.2f}{r["vol_pct"]:>8.2f}{r["score"]:>8.2f}'
        )

    print(
        "\nMayor score = combinacion mas favorable de tendencia + momentum, "
        "penalizando sobrecompra (RSI>70).\n"
        "Es una heuristica transparente, no una prediccion. Decides tu.\n"
    )


if __name__ == "__main__":
    main()

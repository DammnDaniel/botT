"""Descarga velas OHLCV via ccxt y las guarda en data/.

Por defecto: Kraken BTC/EUR 1h (Kraken tiene licencia MiCA y es legal en Espana).
NO uses Binance para residentes UE/Espana: cesa servicios el 1-jul-2026.

Uso:
    python scripts/download_data.py
    python scripts/download_data.py --all     # todos los scan_symbols del config
    python scripts/download_data.py --symbol ETH/EUR --timeframe 4h --since 2022-01-01T00:00:00Z
"""
from __future__ import annotations

import argparse
import csv
import os
import time

import yaml

try:
    import ccxt
except ImportError:
    raise SystemExit("Falta ccxt. Instala dependencias:  pip install -r requirements.txt")


def load_cfg() -> dict:
    with open("config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_all(ex, symbol: str, timeframe: str, since_ms: int, limit: int = 720) -> list[list]:
    rows: list[list] = []
    since = since_ms
    while True:
        batch = ex.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        if not batch:
            break
        rows += batch
        since = batch[-1][0] + 1
        print(f"  {len(rows)} velas...  hasta {ex.iso8601(batch[-1][0])}")
        if len(batch) < limit:
            break
        time.sleep(max(ex.rateLimit, 200) / 1000.0)
    return rows


def download_one(ex, exchange_id: str, symbol: str, timeframe: str, since_ms: int) -> None:
    print(f"Descargando {symbol} {timeframe} de {exchange_id} ...")
    rows = fetch_all(ex, symbol, timeframe, since_ms)
    if not rows:
        print(f"  AVISO: sin datos para {symbol}. Revisa que exista en este exchange.")
        return
    os.makedirs("data", exist_ok=True)
    sym = symbol.replace("/", "-")
    out = os.path.join("data", f"{exchange_id}_{sym}_{timeframe}.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "open", "high", "low", "close", "volume"])
        w.writerows(rows)
    print(f"  OK: {len(rows)} velas guardadas en {out}")


def main() -> None:
    cfg = load_cfg()
    ap = argparse.ArgumentParser()
    ap.add_argument("--exchange", default=cfg["exchange"])
    ap.add_argument("--symbol", default=cfg["symbol"])
    ap.add_argument("--timeframe", default=cfg["timeframe"])
    ap.add_argument("--since", default=cfg["since"])
    ap.add_argument("--all", action="store_true", help="descarga todos los scan_symbols del config")
    args = ap.parse_args()

    ex = getattr(ccxt, args.exchange)({"enableRateLimit": True})
    since_ms = ex.parse8601(args.since)

    symbols = cfg.get("scan_symbols", [cfg["symbol"]]) if args.all else [args.symbol]
    for symbol in symbols:
        download_one(ex, args.exchange, symbol, args.timeframe, since_ms)


if __name__ == "__main__":
    main()

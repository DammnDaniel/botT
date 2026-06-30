"""Entrypoint de la VALIDACION walk-forward (Fase 1).

Corre una optimizacion de parametros con ventana deslizante y reporta el Sharpe
in-sample vs out-of-sample, el numero de combinaciones probadas y el Deflated
Sharpe Ratio (probabilidad de que el resultado no sea fruto del azar/sobreajuste).

Uso:
    python scripts/download_data.py     # primero, datos
    python run_walkforward.py
"""
from __future__ import annotations

import os

import yaml

from tradebot.feed import CSVHistoricFeed
from tradebot.metrics import deflated_sharpe_ratio, sharpe_per_period
from tradebot.strategy.ma_cross import MovingAverageCross
from tradebot.validation import optimize, walk_forward


def data_path(cfg: dict) -> str:
    sym = cfg["symbol"].replace("/", "-")
    return os.path.join("data", f'{cfg["exchange"]}_{sym}_{cfg["timeframe"]}.csv')


def main() -> None:
    with open("config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    path = data_path(cfg)
    if not os.path.exists(path):
        raise SystemExit(f"No existe {path}. Descarga datos:  python scripts/download_data.py")

    bars = CSVHistoricFeed(path, cfg["symbol"]).load()
    if len(bars) < 500:
        print(f"AVISO: solo {len(bars)} velas; el walk-forward necesita historia abundante.")

    # Grid de parametros a explorar (cuanto mayor, mas riesgo de sobreajuste).
    param_grid = {
        "fast": [12, 24, 48],
        "slow": [72, 120, 200],
    }
    factory = lambda fast, slow: MovingAverageCross(fast=fast, slow=slow)
    cost_risk = {
        "starting_cash": cfg["starting_cash"],
        "taker_fee": cfg["taker_fee"],
        "slippage_bps": cfg["slippage_bps"],
        "max_gross_exposure": cfg["max_gross_exposure"],
        "min_order_notional": cfg["min_order_notional"],
        "max_drawdown_halt": cfg["max_drawdown_halt"],
    }

    # Ventanas: ~70% train / 30% test, deslizando.
    train_size = max(2000, len(bars) // 3)
    test_size = train_size // 2
    wf = walk_forward(bars, factory, param_grid, train_size, test_size, cost_risk=cost_risk)

    print("\n=== Walk-forward (out-of-sample) ===\n")
    if not wf["windows"]:
        raise SystemExit("No hubo ventanas suficientes. Descarga mas historia (--since mas antiguo).")

    print(f'{"Ventana":>8}{"Mejor(fast,slow)":>18}{"Sharpe IS":>12}{"Sharpe OOS":>12}{"Pruebas":>9}')
    for w in wf["windows"]:
        p = w["best_params"]
        combo = f'({p["fast"]},{p["slow"]})'
        print(f'{w["start_index"]:>8}{combo:>18}{w["is_sharpe"]:>12.3f}'
              f'{w["oos_sharpe"]:>12.3f}{w["n_trials"]:>9}')

    # Sharpe deflactado sobre los retornos OOS concatenados.
    full = optimize(bars, factory, param_grid, cost_risk)
    trial_sharpes = [r["sharpe"] for r in full]
    oos_sr = sharpe_per_period(wf["oos_returns"])
    dsr = deflated_sharpe_ratio(wf["oos_returns"], trial_sharpes)

    print(f'\nSharpe OOS (por periodo): {oos_sr:.4f}')
    print(f'Combinaciones probadas:   {len(trial_sharpes)}')
    print(f'Deflated Sharpe Ratio:    {dsr:.3f}  (prob. de que NO sea azar; >0.95 = senal fuerte)')
    print("\nSi el Sharpe OOS es <<< que el IS, hay sobreajuste. Lo normal es que la")
    print("mayoria de estrategias 'bonitas' mueran aqui. Eso es el sistema funcionando.\n")


if __name__ == "__main__":
    main()

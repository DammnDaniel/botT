# tradebot — esqueleto de bot de trading (cripto, Python)

Backtester **orientado a eventos** construido sobre un único principio:

> **El mismo código de estrategia corre en backtest, en papel y en real.
> Lo único que cambias es el _adaptador de ejecución_.**

Eso es lo que hace que sea **escalable a dinero real sin reescribirlo**.

> ⚠️ Esto es un punto de partida para **aprender y validar**, no una promesa de
> rentabilidad. Lee **"La cruda realidad"** antes de poner un euro.

> 📋 **¿Continuando el proyecto (o pasándoselo a otra IA)?** Lee **[PLAN.md](PLAN.md)**:
> estado actual, invariantes que no romper y hoja de ruta por fases.

---

## Arquitectura (por qué cada pieza)

Flujo de eventos: `MARKET → (decisión) → ORDER → FILL`

| Archivo | Rol |
|---|---|
| `tradebot/events.py` | Eventos tipados (Market/Signal/Order/Fill). |
| `tradebot/feed.py` | Capa de datos. `CSVHistoricFeed` ahora; un `LiveFeed` (WebSocket) sería el modo real, entregando objetos **idénticos**. |
| `tradebot/engine.py` | El bucle de eventos. Garantiza **sin look-ahead** y fills a la **apertura de la barra siguiente**. |
| `tradebot/strategy/` | Estrategias. Devuelven **exposición objetivo ∈ [-1, 1]**; nunca llaman al broker. |
| `tradebot/execution/` | **El punto de "swap".** `SimulatedExecution` (costes) para backtest/papel; `CcxtLiveExecution` (stub) es donde enchufas el exchange real. |
| `tradebot/risk.py` | Dimensiona la orden y aplica límites (exposición, corte por drawdown). Mismos límites en papel y real. |
| `tradebot/portfolio.py` | Caja, posición, curva de equity. |
| `tradebot/metrics.py` | Sharpe anualizado, max drawdown, comisiones. |

**La idea clave:** estrategia, riesgo y cartera **no cambian nunca**. Solo
intercambias `feed` y `execution` para pasar de backtest → papel → real.

---

## Puesta en marcha

```bash
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate
pip install -r requirements.txt

# 1) Descargar datos (Kraken, legal en España bajo MiCA)
python scripts/download_data.py

# 2) Correr el backtest
python run_backtest.py
```

Todo se configura en `config.yaml` (exchange, símbolo, comisiones, slippage,
riesgo, parámetros de la estrategia).

---

## Modo analizador (sin operar) — empieza por aquí

El analizador es **el bot menos la ejecución**: recorre varios pares, calcula
indicadores (tendencia, RSI, momentum, volatilidad) y los **rankea** por un score
heurístico transparente. No opera: te saca un informe para que **decidas tú**.

```bash
python scripts/download_data.py --all   # baja todos los scan_symbols del config
python analyze.py                        # informe rankeado
```

| Archivo | Rol |
|---|---|
| `tradebot/indicators.py` | SMA, RSI, momentum, ATR% (Python puro). |
| `tradebot/analyzer.py` | Snapshot por par + ranking por score. |
| `analyze.py` | CLI: imprime la tabla rankeada. |

Es el primer paso recomendado: útil desde el día 1, riesgo cero, y **el mismo
código** sobre el que luego se construye el bot.

## Comandos disponibles

```bash
python scripts/download_data.py --all   # baja todos los scan_symbols (Kraken)
python analyze.py                        # informe del analizador (multi-TF + ADX + régimen)
python analyze.py --json --alert         # exporta JSON y avisa del top-N (dry-run sin token)
python run_backtest.py                   # backtest de la estrategia de ejemplo
python run_walkforward.py                # validación out-of-sample + Deflated Sharpe ⭐
python run_paper.py                      # paper trading en vivo (lee datos públicos, no opera real)
python tests/test_all.py                 # suite de regresión (sin red, 8 tests)
```

Módulos nuevos: `validation.py` (walk-forward), `indicators.py` (EMA/MACD/Bollinger/ADX),
`portfolio_backtest.py` (multi-símbolo), `live_runner.py` (paper), `tax_export.py` (FIFO),
`alerts.py` (notificador). Estado completo y hoja de ruta en **[PLAN.md](PLAN.md)**.

## El camino a dinero real (no te saltes pasos)

1. **Backtest con costes reales** — incluido (comisiones + slippage).
2. **Walk-forward / out-of-sample** — valida en datos que la estrategia nunca
   vio. _Es la extensión más importante que te falta; aquí muere la mayoría._
3. **Paper trading sobre datos en vivo** — implementa un `LiveFeed` y sigue
   usando `SimulatedExecution`. Valida fontanería, **no** rentabilidad.
4. **Capital real ridículo** — implementa `CcxtLiveExecution`. La primera etapa
   que dice la verdad.
5. **Escalar poco a poco** vigilando si el slippage real crece con el tamaño
   (eso es la **capacidad** de la estrategia).

Pasar de la etapa 3 a la 4 = **cambiar una clase**:
`SimulatedExecution` → `CcxtLiveExecution`. Esa es toda la gracia.

---

## La cruda realidad (léelo)

- **>80 % de los _day traders_ pierden dinero.** Asume que estás en la mayoría
  hasta que **meses** de dinero real digan lo contrario.
- **El backtest infla los resultados.** Espera 50-80 % de degradación al pasar a
  real (slippage, latencia, fills parciales, impacto de mercado).
- Un buen backtest **no prueba nada**: el proceso sirve para _descartar_
  estrategias barato, no para confirmarlas.
- El slippage fijo de este esqueleto es una **simplificación**; el real escala
  con el tamaño y la liquidez.
- El cortacircuitos de drawdown es de **una vía** (no se reactiva solo).
- La estrategia de ejemplo (cruce de medias) es **didáctica**, no una ventaja.

---

## España (recordatorio)

- **Exchange:** usa **Kraken o Coinbase** (licencia MiCA). **NO Binance** (deja
  la UE el **1-jul-2026**).
- **Impuestos:** ganancias = base del ahorro (**19-30 %**). **Cada swap
  cripto→cripto tributa.** Lleva registro **FIFO** de cada operación. **Modelo
  721** si tienes >50.000 € en cripto custodiada fuera (autocustodia exenta).
- Operar con **tu propio dinero** es legal y no requiere CNMV; gestionar dinero
  de terceros, sí.

# PLAN DE ANÁLISIS Y CONTINUACIÓN — `tradebot`

> **Documento de handoff.** Está escrito para que **otra IA (o tú en otra sesión)**
> pueda leerlo, entender exactamente en qué punto está el proyecto, y **continuar
> sin romper nada**. Léelo entero antes de tocar código.

---

## 0. Cómo usar este documento (instrucciones para la IA que lo lee)

1. **Lee las secciones 1–6 antes de escribir una sola línea.** Contienen el estado
   actual, la filosofía y las **invariantes que NO debes romper**.
2. **Trabaja por fases (sección 7), en orden.** No te saltes la Fase 1 (validación):
   es la que da o quita valor a todo lo demás.
3. **Antes de cada cambio**, comprueba que no violas ninguna invariante de la sección 8.
4. **Verifica con los criterios de aceptación** de cada fase. Hay pruebas de humo
   reproducibles sin red ni dinero.
5. **NUNCA conectes dinero real sin confirmación explícita del humano** (sección 3).
6. Si tienes que elegir entre "impresionante" y "honesto/correcto", elige honesto.
   Este proyecto existe para *descartar* estrategias malas barato, no para fabricar
   curvas de equity bonitas.

---

## 1. Estado actual (a fecha de este documento)

Proyecto **`tradebot`**: esqueleto en **Python** para **probar estrategias de
trading de criptomonedas** de forma seria, con una arquitectura diseñada para que
pasar de *backtest → paper → real* sea un **cambio de una pieza, no una reescritura**.

- **Repo:** `github.com/DammnDaniel/botT` (rama `main`).
- **Ubicación local:** `c:\DEV\test\tradebot`.
- **Lenguaje/deps:** Python 3.11; dependencias mínimas: `ccxt`, `pyyaml` (las métricas
  e indicadores son Python puro, sin numpy/pandas a propósito).

### Qué está construido y VERIFICADO

| Componente | Estado |
|---|---|
| Backtester orientado a eventos, **sin look-ahead** | ✅ compila + prueba de humo OK |
| Costes realistas (comisiones + slippage) | ✅ |
| Módulo de riesgo (exposición, corte por drawdown) | ✅ |
| Métricas (retorno, CAGR, Sharpe anualizado, max drawdown, comisiones) | ✅ |
| Estrategia de ejemplo (cruce de medias) — **didáctica, sin ventaja probada** | ✅ |
| Analizador multi-par (SMA/RSI/momentum/ATR + ranking) | ✅ compila + prueba de humo OK |
| Descarga de datos vía ccxt desde **Kraken** (incl. `--all`) | ✅ escrito (no ejecutado aún) |
| **Validación walk-forward + Deflated/Probabilistic Sharpe** (Fase 1) | ✅ implementado + testeado (sintético) |
| **Analizador avanzado**: EMA/MACD/Bollinger/ADX, multi-TF por resampleo, régimen, `--json`, alertas dry-run (Fase 2) | ✅ implementado + testeado |
| **Realismo**: slippage según tamaño, sizing por volatilidad, backtest multi-símbolo (Fase 3) | ✅ implementado + testeado |
| **Paper trading**: `LiveRunner` + fuentes de barras + persistencia de estado (Fase 4) | ✅ código + testeado con feed simulado (no corrido en vivo) |
| **Export fiscal FIFO** (Fase 6 parcial) | ✅ implementado + testeado |

### Qué NO está hecho todavía (huecos principales)

- ❌ Datos reales descargados (hay que correr `download_data.py` — necesita red).
- ❌ Paper trading **corrido en vivo** (el código está; falta lanzarlo con `run_paper.py`).
- ❌ Ejecución real `CcxtLiveExecution` (es un *stub* a propósito — **Fase 5**, requiere claves + go-ahead humano).
- ❌ Reconexión/reconciliación robustas, dashboard, despliegue (Fases 5–6).
- ❌ Backtest de cartera con **caja/margen compartidos** (el multi-símbolo actual son *sleeves* independientes).

---

## 2. Objetivo y filosofía

**Meta del usuario:** un bot de trading cripto "serio que dé resultados". Pero el
usuario **ya sabe** (se lo explicó este asistente) que:

> El código es la parte fácil (~20%). La parte difícil es encontrar una **ventaja
> estadística real** que sobreviva a comisiones, slippage y competencia. La mayoría
> de bots retail pierden dinero. El proceso está diseñado para **disprovar**
> estrategias barato en cada etapa, no para confirmarlas.

### El principio que lo rige todo (NO romper)

> **El mismo código de estrategia corre en backtest, en papel y en real. Lo único
> que cambias es el _adaptador de ejecución_ (`SimulatedExecution` → `CcxtLiveExecution`)
> y la _fuente de datos_ (`CSVHistoricFeed` → `LiveFeed`).**

Esto se consigue con una **arquitectura orientada a eventos** (`MARKET → SIGNAL →
ORDER → FILL`). La estrategia nunca sabe si los datos son históricos o en vivo, ni si
la orden la rellena un simulador o un broker. Esa paridad es lo que hace que el
sistema sea **escalable a dinero real sin reescribirlo**.

### El camino por etapas (acordado con el usuario)

```
Analizador (sin operar)  →  Bot de señales (semi-auto)  →  validar con capital
ridículo  →  Bot automático.   El MISMO código; solo se añade la última pieza.
```

**Empezar por el analizador** porque: es útil desde el día 1, riesgo cero, y es el
mismo código sobre el que se construye el bot. La auto-ejecución es un **amplificador**:
convierte una ventaja real en dinero y una falsa en pérdidas más rápidas.

---

## 3. Restricciones innegociables

1. **Sin look-ahead.** La estrategia solo ve datos **hasta el cierre de la barra
   actual**. Las órdenes decididas al cierre de la barra `i` se rellenan a la
   **apertura de la barra `i+1`**. Romper esto invalida cualesquiera resultados.
2. **Los costes se modelan siempre** (comisión + slippage). Un backtest sin costes
   miente. Los costes son responsabilidad del *adaptador de ejecución*, no de la
   estrategia.
3. **El riesgo vive en el camino de la orden** (`RiskManager`), no dentro de las
   estrategias. Mismos límites en papel y en real.
4. **Regulación España/UE (crítico):**
   - Exchange: **Kraken o Coinbase** (con licencia **MiCA**). **NO Binance** —
     dejó de dar servicio a residentes UE/España el **1-jul-2026** (sin licencia MiCA).
     **NO Bybit global** (usar `bybit.eu` si acaso). El *testnet* de Binance sirve
     para aprender, pero **no** como destino legal en vivo.
   - Operar con **dinero propio** es legal y no requiere CNMV. Gestionar dinero de
     terceros, sí requiere autorización (no es el caso aquí; mantenerlo así).
5. **Consentimiento para dinero real y red.** No conectes claves reales, no envíes
   órdenes reales, no hagas `push`/deploy ni mandes datos a servicios externos **sin
   go-ahead explícito del humano y destino claro**. Avisa antes de cualquier salida
   de red.
6. **Secretos fuera del repo.** Claves API solo por variable de entorno / `.env`
   (ya en `.gitignore`). Permisos mínimos en la API (trading sí, **retiros NO**).

---

## 4. Mapa del repositorio (archivo por archivo)

```
tradebot/
├── PLAN.md                  ← este documento
├── README.md                ← guía rápida de uso
├── requirements.txt         ← ccxt, pyyaml
├── config.yaml              ← TODA la configuración (mercado, costes, riesgo, scanner)
├── .gitignore               ← ignora data/, .env, venv, __pycache__
├── run_backtest.py          ← entrypoint del BACKTEST
├── analyze.py               ← entrypoint del ANALIZADOR (sin operar)
├── scripts/
│   └── download_data.py     ← baja OHLCV vía ccxt (flag --all para todos los pares)
├── data/                    ← CSVs descargados (ignorado por git)
└── tradebot/                ← el paquete
    ├── events.py            ← Side, MarketEvent, SignalEvent, OrderEvent, FillEvent
    ├── feed.py              ← DataFeed (ABC), CSVHistoricFeed
    ├── engine.py            ← BacktestEngine (el bucle de eventos)
    ├── portfolio.py         ← Portfolio (caja, posición, equity_curve, fills)
    ├── risk.py              ← RiskManager (sizing + límites)
    ├── metrics.py           ← compute_metrics + TIMEFRAME_PERIODS
    ├── indicators.py        ← sma, rsi, momentum_pct, atr_pct (Python puro)
    ├── analyzer.py          ← analyze_symbol, scan
    ├── strategy/
    │   ├── base.py          ← Strategy (ABC): target(history) -> float en [-1,1]
    │   └── ma_cross.py      ← MovingAverageCross (ejemplo didáctico)
    └── execution/
        ├── base.py          ← ExecutionAdapter (ABC): execute(order, bar) -> FillEvent
        ├── simulated.py     ← SimulatedExecution (comisión + slippage)  ← backtest/paper
        └── ccxt_live.py     ← CcxtLiveExecution (STUB, lanza NotImplementedError) ← real
```

### Contratos clave (firmas que el resto del código asume)

- **`Strategy.target(history: list[MarketEvent]) -> float`** — devuelve exposición
  objetivo en `[-1, 1]` (`+1` largo pleno, `0` fuera, `-1` corto pleno). Usa **solo**
  `history` (barras hasta ahora). No conoce broker ni cartera.
- **`RiskManager.build_order(target, equity, price, position, symbol, ts) -> OrderEvent | None`**
  — traduce la exposición objetivo en una orden para alcanzar esa posición; `None`
  si el delta es menor que `min_order_notional`.
- **`ExecutionAdapter.execute(order: OrderEvent, bar: MarketEvent) -> FillEvent`** —
  en backtest/paper rellena contra `bar` (apertura + slippage + comisión); en real
  ignora `bar`, envía al exchange y devuelve el fill real. **Este es el punto de swap.**
- **`BacktestEngine.run()`** — bucle: (1) rellena orden pendiente a la apertura de la
  barra; (2) valora a cierre y registra equity; (3) cortacircuitos por drawdown;
  (4) `strategy.target(bars[:i+1])`; (5) `risk.build_order(...)` deja la orden
  pendiente para la apertura siguiente.
- **`Portfolio`** — `apply_fill`, `equity(price)`, `record_equity(ts, equity)`;
  expone `cash`, `position`, `trades`, `commissions_paid`, `equity_curve`, `fills`.

---

## 5. Cómo ejecutar y verificar

```bash
cd c:\DEV\test\tradebot
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate
pip install -r requirements.txt

# Analizador (necesita datos):
python scripts/download_data.py --all     # baja todos los scan_symbols (Kraken)
python analyze.py                          # informe rankeado

# Backtest:
python scripts/download_data.py            # baja el par único de config.yaml
python run_backtest.py                     # métricas + comparación Buy & Hold
```

**Verificación sin red ni dinero** — hay una suite portable en el repo:

```bash
python tests/test_all.py    # 8 tests, sin red/ccxt/yaml; sale !=0 si algo falla
```

Cubre motor, analizador, validación walk-forward, realismo (Fase 3), live runner
(Fase 4), export fiscal FIFO (Fase 6) y las 6 correcciones de la revisión
adversarial. **Añade un test aquí con cada cambio** y mantén el suite en verde.

**Comprobación de compilación:** `python -m py_compile run_backtest.py analyze.py
scripts/download_data.py tradebot/*.py tradebot/strategy/*.py tradebot/execution/*.py`.

---

## 6. Limitaciones / simplificaciones conocidas (a mejorar, NO son bugs)

| Simplificación | Dónde | Cómo se arregla |
|---|---|---|
| **Slippage fijo** (bps), no escala con tamaño/liquidez | `execution/simulated.py` | Fase 3 |
| **Backtest de un solo símbolo** (long/flat o long/short) | `engine.py`, `portfolio.py` | Fase 3 |
| **Cortacircuitos de drawdown de una vía** (no se reactiva) | `engine.py` | Fase 3 |
| **Corto ignora margen/borrow/financiación** | `portfolio.py` | Fase 3 |
| **RSI de medias simples** (no Wilder) | `indicators.py` | opcional |
| Sizing por **exposición fija**, no por volatilidad/stop | `risk.py` | Fase 3 |
| **Sin walk-forward / out-of-sample** | (no existe) | **Fase 1** |
| **Sin ejecución real** (stub) | `execution/ccxt_live.py` | Fase 5 |
| **Sin persistencia/reconexión/reconciliación** | (no existe) | Fases 4–5 |
| Score del analizador es **heurístico**, no predictivo | `analyzer.py` | Fase 2 |

---

## 7. Hoja de ruta por fases (el núcleo)

> Regla de oro: **una fase no está "hecha" hasta cumplir su criterio de aceptación.**
> Trabaja en ramas; mantén `main` siempre ejecutable.

### Fase 0 — Arranque y primer dato real
- **Objetivo:** ver el sistema funcionando con datos reales de Kraken.
- **Tareas:** crear venv, instalar deps, `download_data.py --all`, `analyze.py`,
  `download_data.py`, `run_backtest.py`.
- **Tocar:** nada de código (solo ejecutar). Si un par no existe en Kraken con
  cotización EUR, ajústalo en `config.yaml: scan_symbols`.
- **Criterio de aceptación:** hay un CSV por par en `data/`; el analizador imprime
  la tabla; el backtest imprime métricas + `Buy & Hold %`.
- **Trampas:** Kraken puede tardar (rate limit); algunos altcoins no tienen par
  `/EUR` (usa `/USD` o quítalos). El volumen de ccxt viene en unidades **base**.

### Fase 1 — Validación honesta ⭐ (LA MÁS IMPORTANTE) — ✅ HECHA
> Implementado: `tradebot/validation.py` (ListFeed, `optimize`, `walk_forward`),
> `metrics.py` (`probabilistic_sharpe_ratio`, `deflated_sharpe_ratio`), `run_walkforward.py`.
> Pendiente del usuario: correrlo con datos reales (`python run_walkforward.py`).
- **Objetivo:** dejar de creerte el backtest. Medir sobreajuste.
- **Tareas:**
  1. Añadir `ListFeed(DataFeed)` en `feed.py` que envuelva una lista de `MarketEvent`
     ya cargada (para correr el engine sobre sub-ventanas sin releer CSV).
  2. Crear `tradebot/validation.py` con `walk_forward(bars, strategy_factory,
     param_grid, train, test, step)`: ventana deslizante; en cada paso optimiza
     parámetros en *train* y evalúa en *test* (out-of-sample); concatena los tramos
     *test* en una curva OOS única.
  3. Añadir a `metrics.py` el **Deflated Sharpe Ratio** (Bailey & López de Prado):
     penaliza el Sharpe por el nº de combinaciones probadas y la longitud de la serie.
  4. Crear `run_walkforward.py` que reporte Sharpe **in-sample vs out-of-sample** y
     el nº de pruebas realizadas.
- **Tocar:** `feed.py` (+ListFeed), nuevo `validation.py`, `metrics.py`, nuevo
  `run_walkforward.py`.
- **Criterio de aceptación:** puedes optimizar `(fast, slow)` y ver que OOS suele ser
  **mucho peor** que IS; el sistema dice cuántas combinaciones probó y deflacta el Sharpe.
- **Trampas:** **jamás** optimices sobre todo el dataset y "valides" sobre el mismo.
  Reserva un *hold-out* final intocable. Más combinaciones probadas = más sobreajuste:
  declara siempre el nº de pruebas.

### Fase 2 — Analizador más potente — ✅ HECHA
> Implementado: `indicators.py` (ema, macd_hist, bollinger_pctb, rolling_volatility,
> adx), `analyzer.py` (resampleo multi-TF, régimen ADX, sub-scores), `analyze.py`
> (`--json`, `--alert`), `alerts.py` (notificador dry-run, sin red).
- **Objetivo:** mejor apoyo a la decisión + salida consumible por otra IA/herramienta.
- **Tareas:**
  1. Más indicadores en `indicators.py`: `ema`, `macd`, Bollinger `%b`, `adx`,
     canales de Donchian, z-score de volumen, volatilidad realizada.
  2. `analyzer.py`: señal **multi-timeframe** (combinar 1h + 4h + 1d), **detección de
     régimen** (tendencia vs rango con ADX), exponer sub-scores y normalizar el score.
  3. Salida estructurada: `analyze.py --json` → `data/report_<ts>.json` (para que
     otra herramienta/IA lo consuma).
  4. `tradebot/alerts.py`: notificador (Telegram vía `requests`, o webhook).
     `analyze.py --alert` manda el top-N si supera un umbral. Token por env var.
- **Tocar:** `indicators.py`, `analyzer.py`, `analyze.py`, nuevo `alerts.py`, `config.yaml`.
- **Criterio de aceptación:** `--json` escribe el informe; las alertas funcionan en
  *dry-run* (imprimen en consola si no hay token).
- **Trampas:** el token NUNCA en el repo. El score sigue siendo heurística, no profecía;
  etiquétalo como tal en la salida.

### Fase 3 — Realismo del backtest — ✅ HECHA (parcial honesta)
> Implementado: slippage según tamaño (`simulated.py`, `impact_coef`), `price_field`
> para fills al cierre, sizing por volatilidad (`risk.py` `target_volatility` +
> motor que pasa la volatilidad), tope `max_order_notional`, backtest multi-símbolo
> por *sleeves* (`portfolio_backtest.py`). PENDIENTE: cartera con caja/margen
> compartidos y stop-loss por ATR (refactor mayor, deliberadamente diferido).
- **Objetivo:** que el backtest no sea optimista; modelar capacidad.
- **Tareas:**
  1. **Slippage dependiente del tamaño** en `simulated.py`:
     `slip = base_bps + impact * (order_notional / bar_volume_notional)` (o raíz
     cuadrada). `bar_volume_notional = bar.volume * bar.close`.
  2. **Backtest multi-símbolo / cartera**: generalizar a varias posiciones
     (refactor grande; documentar). Mantener la invariante de no look-ahead.
  3. **Riesgo:** sizing por volatilidad (ATR), stop-loss por ATR, condiciones de
     reactivación tras drawdown.
- **Tocar:** `simulated.py`, `engine.py`, `portfolio.py`, `risk.py`.
- **Criterio de aceptación:** con tamaño grande relativo al volumen, el rendimiento
  **empeora** (señal de límite de capacidad).
- **Trampas:** el corto sin coste de financiación es irreal; si vas a shortear en
  serio, modélalo.

### Fase 4 — Paper trading (datos en vivo, dinero ficticio) — ✅ CÓDIGO HECHO
> Implementado: `live_runner.py` (`LiveRunner`, `MockBarSource`, `CcxtBarSource`
> con import perezoso, persistencia de estado atómica), `run_paper.py`. Testeado
> con feed simulado (determinista, sobrevive reinicios). PENDIENTE del usuario:
> lanzarlo en vivo (`python run_paper.py` — lee datos públicos, no envía órdenes).
> PENDIENTE de código: reconexión/huecos robustos, recargar historial al reiniciar.
- **Objetivo:** dress rehearsal real: fontanería, latencia, reconexión — sin riesgo.
- **Tareas:**
  1. `LiveFeed(DataFeed)` que use ccxt (`fetch_ohlcv` del último cierre, o `ccxt.pro`
     websocket) y emita `MarketEvent` en tiempo real, usando el **timestamp del
     exchange**, no el reloj del PC.
  2. Un `LiveRunner` que, al cerrar cada vela: `strategy.target(history)` →
     `risk.build_order` → `execution.execute`. En paper usa `SimulatedExecution`
     alimentado por el precio en vivo.
  3. **Persistencia** de posición/curva (json o sqlite) para sobrevivir reinicios.
- **Tocar:** `feed.py` (+LiveFeed), nuevo `live_runner.py`, persistencia.
- **Criterio de aceptación:** corre en vivo contra Kraken, "opera" en simulado,
  registra equity; comparas su comportamiento con el backtest del mismo periodo →
  mides la divergencia (debería existir).
- **Trampas:** reconexión, huecos de datos, rate limits; nunca rellenar la barra en
  curso (incompleta).

### Fase 5 — Ejecución real (dinero ridículo) ⚠️
- **Objetivo:** la primera etapa que dice la verdad sobre fills/slippage/emociones.
- **Tareas:**
  1. Implementar `CcxtLiveExecution.execute()`: `create_order` (market o limit),
     leer el fill (sondeo/ws), devolver `FillEvent` con precio/comisión **reales**.
  2. **Idempotencia** (`clientOrderId`) y **reconciliación** al arrancar (posiciones
     y órdenes del exchange = fuente de verdad).
  3. **Kill switch** automático (drawdown/anomalía) y manual (archivo señal/endpoint):
     aplanar todo y parar.
  4. **Límites duros** en `RiskManager`: notional máximo por orden, exposición máxima,
     nº máximo de órdenes/min.
- **Tocar:** `execution/ccxt_live.py`, `risk.py`, `live_runner.py`.
- **Criterio de aceptación:** una orden real mínima se ejecuta y reconcilia; el kill
  switch aplana de verdad.
- **⚠️ Bloqueante — pedir confirmación humana explícita ANTES de:** usar claves reales.
  Requisitos: (a) API key con permisos mínimos (trading sí, **retiros no**),
  (b) capital que se pueda perder entero, (c) haber pasado fases 1–4. Exchange MiCA
  (Kraken/Coinbase), **no Binance**.

### Fase 6 — Operación y cumplimiento — ⏳ PARCIAL (export fiscal hecho)
> Implementado: `tax_export.py` (FIFO en EUR, comisiones imputadas, CSV con fechas
> ISO). Testeado con casos conocidos. PENDIENTE: logging estructurado, dashboard,
> despliegue, y swaps cripto-cripto valorados en EUR (el export actual asume par /EUR).
- **Objetivo:** correr desatendido y declarar bien.
- **Tareas:** logging estructurado; dashboard (Streamlit/Grafana) con equity/drawdown/
  exposición/desconexiones; despliegue en VPS región UE con reinicio automático y
  backups del estado; **export fiscal** desde `portfolio.fills` (fecha, par, cantidad,
  precio, comisión) aplicando **FIFO en EUR**; recordatorio de que **cada swap
  cripto-cripto tributa** y del **Modelo 721** (>50.000 € custodiados fuera).
- **Criterio de aceptación:** corre solo, alerta ante problemas, y produce un CSV de
  operaciones listo para el cálculo de plusvalías.

---

## 8. Convenciones e invariantes que NO romper

1. **No look-ahead** (ver sección 3.1). La estrategia recibe `bars[:i+1]`; los fills
   son a la apertura siguiente.
2. **La estrategia no llama al broker ni conoce la cartera.** Solo mira datos y
   devuelve `target ∈ [-1, 1]`.
3. **El único punto de swap a real es el `ExecutionAdapter`** (+ `DataFeed`). No metas
   lógica de exchange en estrategia/riesgo/cartera.
4. **Los costes los aplica el adaptador de ejecución**, nunca la estrategia.
5. **El riesgo es un módulo en el camino de la orden**, compartido por paper y real.
6. **Dependencias mínimas.** Indicadores/métricas en Python puro salvo necesidad real.
   Si añades numpy/pandas, justifícalo.
7. **Comentarios en español, identificadores en inglés** (estilo del repo actual).
8. **Secretos por entorno**, nunca commiteados. `data/` y `.env` están en `.gitignore`.
9. **`main` siempre ejecutable.** Cambios grandes en ramas.
10. **Honestidad estadística > resultados bonitos.** Reporta nº de pruebas, costes,
    drawdown y la comparación con Buy & Hold; nunca escondas el coste ni el riesgo.

---

## 9. Registro de decisiones (rationale)

- **Arquitectura event-driven** (no vectorizada): da paridad backtest↔real por
  construcción y previene el look-ahead estructuralmente. El error nº1 que mata bots
  es tener dos códigos (un backtest en pandas + un bot en vivo aparte) que divergen.
- **Fills a la apertura de la barra siguiente:** no puedes ejecutar al mismo precio
  que usaste para decidir; eso sería trampa (look-ahead).
- **Kraken por defecto:** licencia MiCA, legal en España. **Binance NO** (salió de la
  UE el 1-jul-2026). Alternativa: Coinbase.
- **Par en EUR:** el usuario es residente en España; evita un salto FX extra.
- **Analizador primero:** útil desde el día 1, riesgo cero, mismo código que el bot.
- **Python puro en indicadores/métricas:** menos dependencias, más portable, fácil de
  auditar; se puede cambiar si el rendimiento lo exige.

---

## 10. Chuleta legal/fiscal España (para las fases reales)

- Operar con **dinero propio** = legal, sin CNMV. Gestionar el de terceros = requiere
  autorización (no hacerlo).
- Ganancias = **base del ahorro** del IRPF: 19% (≤6.000 €), 21% (6.000–50.000),
  23% (50.000–200.000), 27% (200.000–300.000), 30% (>300.000).
- **Cripto:** cada **swap cripto→cripto** y cada conversión a stablecoin es **hecho
  imponible**. Un bot de alta frecuencia genera miles de eventos → exportar todo y
  aplicar **FIFO** en EUR.
- **Regla de los dos meses** (recompra con pérdida): aplica claramente a acciones;
  en cripto hay doctrina reciente de que no aplica (terreno discutido).
- **Modelo 721** (informativo): si >50.000 € en cripto custodiada fuera de España al
  31-dic (autocustodia con tus llaves = **exenta**). **Modelo 720** para valores/
  cuentas en brokers extranjeros >50.000 €.
- Esto es información general, **no** asesoramiento fiscal: confirmar con un asesor.

---

## 11. Glosario

- **Look-ahead bias:** usar datos del futuro que no tendrías en ese instante. Mata
  cualquier backtest.
- **Slippage:** diferencia entre el precio que esperabas y el de ejecución real.
- **Market impact / capacidad:** tu propia orden mueve el precio en tu contra, peor
  cuanto más grande. Capacidad = capital máximo antes de que la ventaja se evapore.
- **Walk-forward / out-of-sample:** validar en datos que la estrategia nunca vio.
- **Deflated Sharpe Ratio:** Sharpe corregido por el nº de pruebas y la forma de la
  distribución; combate el sobreajuste por selección.
- **MiCA:** regulación cripto de la UE; define qué exchanges son legales.

---

## 12. Prompt listo para la siguiente IA

> Copia esto como instrucción inicial al continuar el proyecto en otra IA:

```
Eres un ingeniero continuando el proyecto "tradebot" (bot/analizador de trading
cripto en Python). Repo: github.com/DammnDaniel/botT. Lee PLAN.md ENTERO antes de
actuar. Respeta TODAS las invariantes de la sección 8 (especialmente: nada de
look-ahead; la estrategia solo devuelve target en [-1,1] y no toca el broker; el
único punto de swap a real es el ExecutionAdapter; los costes los aplica la
ejecución; el riesgo es un módulo en el camino de la orden). Trabaja por fases en
orden (sección 7); la Fase 1 (validación walk-forward / out-of-sample) es la
prioridad. Exchange Kraken o Coinbase (MiCA), NUNCA Binance para la UE. Mantén
dependencias mínimas y main siempre ejecutable, con una prueba de humo por cambio.
NO conectes dinero real ni claves API ni hagas push/deploy sin confirmación
explícita del humano. Prioriza correcto y honesto sobre impresionante. Al terminar
cada fase, valida su criterio de aceptación y resume qué cambiaste y por qué.
```

---

_Fin del plan. Si algo de aquí contradice el código, gana el código: actualiza este
documento._

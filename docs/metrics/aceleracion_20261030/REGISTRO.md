# Registro de pruebas: aceleración de punta a punta

Cuaderno de las pruebas de [`PLAN.md`](PLAN.md). Cada prueba tiene una entrada, también las que
fallan o se descartan. Si una prueba no tiene comando, condiciones, datos y decisión, no cuenta.

La referencia de cada prueba es la configuración con todo lo mantenido hasta ese momento.
Mientras no se mida, B0 es la línea base de la prueba 0.4.

## PC

| | |
|---|---|
| CPU (modelo, núcleos físicos/lógicos) | Intel Core i5-8250U @ 1,60 GHz, 4/8 |
| RAM | 15,9 GB (3,0–3,4 GB libres durante las mediciones A/A) |
| Sistema operativo | Windows 10 Home 10.0.19045 |
| Versión de Ollama | 0.40.13, solo CPU, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1` |
| Modelos (`ollama list`) | gemma4:e2b, qwen2.5:3b, lfm3:1.7b-qad-q4_0 (y qwen2.5-coder:3b) |
| Whisper de referencia | faster-whisper small |

## Resumen

Δ es la diferencia pareada por frase frente a la referencia en «Empieza a hablar» (preguntas
libres). Un valor negativo es una mejora.

| Prueba | Fecha | Commit | Cambio | Δ mediana | Δ p90 | % frases mejor | Calidad | Decisión |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 30/10 | `fb0da9c` | Estadísticas de Ollama y marcas del primer fragmento | — | — | — | tests ✓ | mantener (instrumentación) |
| 0.2 | 30/10 | `f03fa79` | Arreglo de `prompt.py` | — | — | — | tests ✓ | mantener (herramienta) |
| 0.3 | 30/10 | `f6a6337` | Diagnóstico `cache_prefijo.py` | — | — | — | tests ✓ | mantener (herramienta) |
| 0.3b | 31/10 | `5628109` | Asistente `aceleracion.py` | — | — | — | tests ✓ | mantener (herramienta) |
| 0.5 | 31/10 | `d4f097c` | Línea base con la placa (primero; da el corpus C0) | — | — | — | WER 5,6 %, intención 100 % | referencia (sin percibida: log de la placa vacío) |
| 0.4 | 31/10 | `d4f097c` | Línea base en el PC (A/A) | Δ_AA = 0,24 s | +0,32 | 54 % | WER 5,6 %, intención 100 % | referencia; umbral de ganancia 0,49 s |

## Entradas

Plantilla (copiar por prueba):

```markdown
### <número> — <nombre>

- **Fecha y hora:**
- **Commit:**
- **Cambio y variables:** p. ej. `TTS_EDGE_STREAMING=1`
- **Referencia:** prueba <n>
- **Condiciones:** RAM libre, `ollama ps` (residente), otros procesos, red (si interviene edge-tts)
- **Comando:**
- **Hipótesis previa** (antes de medir):
- **Resultado:** n, mediana y p90 de «Empieza a hablar», Δ pareada, % de frases que mejoran,
  métricas propias (prefill, tok/s, STT, último fragmento…), WER, intención, alfabeto, errores
- **Decisión:** mantener / descartar / repetir, y por qué, según el criterio del plan
- **Datos:** `p<n>_<nombre>/`
```

### 0.1 — Estadísticas de Ollama y marcas del primer fragmento

- **Fecha:** 30/10. **Commit:** `fb0da9c`.
- **Cambio:** cada consulta guarda las estadísticas finales de Ollama en `metadata.llm_stats`
  (`prompt_tokens` = tokens de prompt que procesó de verdad, `prompt_s`, `eval_tokens`, `eval_s`,
  `load_s`, `total_s`) y tres duraciones nuevas:
  - `llm_primer_fragmento`: del inicio del LLM a que el segmentador entrega el primer fragmento;
  - `tts_primer_byte`: del pedido a edge-tts a su primer MP3, es decir, su coste fijo;
  - `tts_primer_fragmento`: TTS completo del primer fragmento.

  `e2e` las informa en la tabla de latencias y en una tabla nueva, «LLM (Ollama)». El panel las
  añade a `resultados.csv`.
- **Prueba automática:** `test_llm_ollama.py::test_metricas_del_ultimo_chunk` (conversión de ns a s),
  `test_streaming.py` (duraciones nuevas y marca del primer byte de edge-tts) y
  `test_benchmark.py::test_ciclo_completo` (columnas, resumen y tabla del informe). Pasan: 51
  pruebas, 4 omitidas.
- **Decisión:** mantener. Es instrumentación sin efecto en el flujo: las consultas solo hacen
  operaciones de diccionario de más.

### 0.2 — Arreglo de `src/benchmark/prompt.py`

- **Fecha:** 30/10. **Commit:** `f03fa79`.
- **Cambio:** llamaba a `client._preguntar_ollama` y `client._preguntar_groq`, que ya no existían, y
  fallaba en la primera pregunta. Ahora lee la respuesta cruda de `client._stream_crudo` (sin el
  reintento ni el filtro de idioma de `ask()`, como antes) y anota los tokens y el tiempo de prompt.
- **Prueba automática:** `tests/test_prompt.py` (24 preguntas, historial, respuesta cruda, resumen).
- **Decisión:** mantener.

### 0.3 — Diagnóstico de caché de prefijo (`src/benchmark/cache_prefijo.py`)

- **Fecha:** 30/10. **Commit:** `f6a6337`.
- **Cambio:** herramienta nueva con tres escenarios:
  - A: preguntas independientes, como `e2e`;
  - B: conversación con la poda actual de `memory.py`, como la placa;
  - C: conversación con poda por bloques.

  El porcentaje reutilizado se estima con una petición de referencia en frío por escenario
  (detalles en la cabecera del módulo).
- **Prueba automática:** `tests/test_cache_prefijo.py`, con un Ollama falso que solo reutiliza si
  la petición nueva amplía exactamente la anterior. Comprueba tres cosas:
  - A no reutiliza;
  - B reutiliza hasta el turno 6 y deja de hacerlo desde la primera poda (turno 7);
  - C solo pierde la caché en los turnos de poda.

  Esta prueba ya confirma, sobre el simulador, el problema de la poda de `memory.py` que motiva el
  paso 2.2.
- **Decisión:** mantener. Se usa en 1.2, 2.x y 5.x.

### 0.3b — Asistente de medición (`src/benchmark/aceleracion.py`)

- **Fecha:** 31/10. **Commit:** `5628109`.
- **Cambio:** subcomandos `comprobar`, `fijar-corpus`, `medir` y `comparar`:
  - `medir` fija los parámetros comunes del plan (C0, 3 repeticiones, 2 de calentamiento, sin
    medir la red, Whisper small), guarda `condiciones.json` (CPU, RAM, Ollama y modelos cargados,
    commit, variables) y copia aquí `informe.md`, `resultados.json`, `consultas.jsonl` y
    `condiciones.json`;
  - `comparar` hace la comparación pareada por frase y aplica la regla del plan (o calcula Δ_AA
    con `--aa`).
- **Cambio de orden:** la sesión con la placa (0.5) va antes que la A/A (0.4), y sus grabaciones
  son el corpus C0.
- **Prueba automática:** `tests/test_aceleracion.py`, 11 pruebas. Cubren:
  - comparación y veredictos (mantener, repetir y descartar por calidad o por pocas frases);
  - Δ_AA y sus avisos;
  - el bloque markdown;
  - variantes de una misma ejecución;
  - `fijar-corpus` con WAV ausentes;
  - condiciones sin Ollama;
  - `medir` con `e2e` simulado (argumentos y archivos publicados).

  En total pasan 62 pruebas.
- **Decisión:** mantener.

### 0.5 — Línea base con la placa

- **Fecha y hora:** 31/10, 12:51–13:31 (sesión de panel `20261031_125135`).
- **Commit:** `d4f097c` (firmware `esp32dev` de esta rama, flasheado el mismo día).
- **Cambio y variables:** ninguno; `b0=local,OLLAMA_MODEL=gemma4:e2b`, Whisper small,
  `OLLAMA_KEEP_ALIVE=-1m`. El perfil local responde con edge-tts (`es-CU-ManuelNeural`), así que
  el TTS sí usa internet.
- **Hipótesis previa:**
  - percibida (desde que acaba la voz hasta que suena NEO) de 11–12 s de mediana, con el prompt
    corto y gemma4:e2b;
  - unos 150–170 tokens de prompt procesados por consulta (sin caché de prefijo);
  - 0–1 esperas por datos por respuesta;
  - WER ≤ 6 %.
- **Condiciones:** sala sin anotar (distancia, ruido y quién lee no se registraron). La placa
  conectó al servidor LOCAL (LAN) por la wifi del móvil (172.20.10.x). VPN activa en el PC
  (salida por LAX): bajada 1,2 Mbit/s, subida 0,5 Mbit/s, latencia a edge-tts 233 ms en la última
  medición del panel; la primera medición de red dio error.
- **Comando:** guía B de [`PLAN.md`](PLAN.md#guía-de-la-fase-0-qué-hacer-en-el-pc-y-con-la-placa);
  `fijar-corpus logs/panel/20261031_125135`.
- **Resultado:** 31 frases (24 libres, 7 comandos), 0 errores, 3 frases repetidas con «Descartar»
  (f16 ×2, f19 ×1).
  - Preguntas libres, servidor: «Empieza a hablar» 10,66 s (p90 18,38); STT 2,55; primer token
    4,13; primer fragmento del LLM 4,98; primer byte de edge-tts 2,61 (p90 7,49); TTS del primer
    fragmento 3,22 (p90 9,71).
  - Ollama: 140 tokens de prompt procesados (p90 143), prefill 2,04 s a 67 tok/s, generación
    14 tok/s, carga 0,01 s.
  - Comandos: «Empieza a hablar» 7,48 s (p90 16,20), handler 1,37 s.
  - WER 5,6 % (9,7 % con tildes), CER 1,3 %, 80,6 % de frases exactas, intención 100 %.
  - **Latencia percibida: sin datos.** El log del monitor (`device-monitor-261031-131128.log`) quedó
    vacío: el monitor se abrió cuando la placa aún no estaba conectada por USB y no capturó nada.
    Tampoco hay recuento de esperas por datos.
- **Decisión:** referencia. El corpus C0 queda fijado con estas 31 grabaciones. La hipótesis de
  tokens se cumple por abajo (140) y la de WER se cumple; la percibida queda pendiente de una
  sesión corta con el monitor capturando.
- **Datos:** `p0_placa/` (`informe.md`, `resultados.csv`).

### 0.4 — Línea base en el PC y prueba A/A

- **Fecha y hora:** p0_a1 31/10 13:35; p0_a2 31/10 18:28.
- **Commit:** `d4f097c` (con archivos sin seguimiento ajenos al código medido).
- **Cambio y variables:** ninguno; `b0=local,OLLAMA_MODEL=gemma4:e2b`, C0, 3 repeticiones, 2 de
  calentamiento, Whisper small, edge-tts.
- **Hipótesis previa:**
  - «Empieza a hablar» de 9–9,5 s de mediana en el servidor;
  - STT ~2,4 s;
  - primer token ~3 s, con ~150–170 tokens procesados por consulta (gemma no reutiliza el
    prefijo);
  - TTS del primer fragmento ~2,9 s, de los que ~1,9 s son el primer byte de edge-tts;
  - Δ_AA ≤ 0,3 s.
- **Condiciones:** RAM libre 3,0 / 3,4 GB; `ollama ps`: solo gemma4:e2b (1,0 GB, 100 % CPU,
  contexto 2048). VPN activa en el PC, que afecta a edge-tts.
- **Comando:** guía C de [`PLAN.md`](PLAN.md#guía-de-la-fase-0-qué-hacer-en-el-pc-y-con-la-placa).
- **Resultado:** n = 72 por medición (24 libres × 3), 0 errores de 93 en cada una.

  | Preguntas libres, mediana (p90) | p0_a1 | p0_a2 |
  |---|---|---|
  | **Empieza a hablar** | 13,86 (21,73) | 13,74 (22,04) |
  | STT | 2,70 | 2,51 |
  | LLM, primer token | 5,13 | 4,42 |
  | LLM, primer fragmento | 6,23 | 5,67 |
  | edge-tts, primer byte | 2,89 (6,05) | 4,05 (10,17) |
  | TTS del primer fragmento | 3,76 (12,77) | 5,21 (13,53) |
  | Prefill | 3,04 s, 45 tok/s | 2,31 s, 60 tok/s |
  | Generación | 8,7 tok/s | 9,7 tok/s |
  | Tokens de prompt procesados | 140 | 140 |
  | Carga del modelo | 0,01 s | 0,01 s |

  `comparar --aa`: Δ pareada −0,24 s, Δ p90 +0,32 s, mejoran el 54 % de las frases, |Δ| por
  frase p90 8,29 s. WER 5,6 %, intención 100 %, 100 % alfabeto latino en ambas.
- **Decisión:** referencia. **Δ_AA = 0,24 s**; umbral de ganancia para las pruebas siguientes
  max(0,2; 2·Δ_AA) = **0,49 s**. La medición es válida (Δ_AA < 0,5 s, sin recargas del modelo).
  B0 = p0_a1. La hipótesis falla: «Empieza a hablar» está ~4,5 s por encima de lo previsto. El
  primer token (4,4–5,1 s frente a ~3 s) y el TTS por edge-tts (con VPN) explican casi toda la
  diferencia. Las medianas se compensan, pero cada etapa varía mucho entre mediciones (el prefill
  ±0,7 s, el primer byte de edge-tts ±1,2 s). El |Δ| por frase es grande, así que las pruebas
  que toquen el TTS por red necesitan más margen que el Δ_AA global.
- **Datos:** `p0_a1/` y `p0_a2/` (`comparacion_aa.md` con la salida de `comparar`).

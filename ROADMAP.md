# ROADMAP — NEO Robot Asistente de Voz

Principio general: cada módulo se prueba en aislamiento antes de integrarse con módulos posteriores.
No se avanza al módulo N+1 sin tener el N verificado en hardware o entorno real.

El plan se organiza en dos etapas. Las fases originales completadas se conservan en el
[Histórico](#histórico-de-fases-completadas); lo que no entra en ninguna etapa queda en el
[Backlog](#backlog-fuera-de-las-entregas).

---

## Calendario

Las fechas originales (23/10 y 30/10) pasaron. El 20/11 se replanificó para cerrar el proyecto:
la **Etapa 1** termina lo que ya está casi hecho y deja NEO encapsulado y actualizable por WiFi;
todo lo que requiere desarrollo nuevo pasa a la **Etapa 2**.

| Etapa | Alcance | Estado |
|---|---|---|
| Etapa 1 — cierre | 1.1 wake word, 1.2 conversación, 1.3 batería, 1.4 consumo, 1.6 autonomía real, 1.7 OTA, 1.8 aceleración (Fases 1 y 3) y, al final, 1.5 documentación y vídeo | EN CURSO (ver [plan de cierre](#plan-de-cierre-de-la-etapa-1-2011)) |
| Etapa 2 | 2.1 modo sin conexión, 2.2 relé ESP-12F por voz; opcionales: 2.4 segundo micrófono, 2.5 reconocimiento facial | PENDIENTE |

---

## Plan de cierre de la Etapa 1 (20/11)

Lo que se podía hacer sin la placa ya está hecho (20/11): OTA con rollback en el firmware,
herramientas de consumo y descarga con el INA219 en el lado de la batería, streaming de
edge-tts y síntesis en paralelo detrás de variables de entorno, y la calificación a ciegas
de modelos. Lo que queda necesita la placa, el PC de referencia o a una persona. Orden
(los comandos exactos, paso a paso, están en [`docs/cierre-etapa1.md`](docs/cierre-etapa1.md)):

| # | Paso | Cierra | Dónde | Tiempo de reloj | Guía |
|---|---|---|---|---|---|
| 1 | ~~Flashear por USB el firmware con OTA y comprobar una subida por WiFi~~ hecho el 20/11 | 1.7 | placa + PC | 20 min | [`docs/ota.md`](docs/ota.md) |
| 2 | ~~Montar el INA219 en el lado de la batería, reflashear el D1 Mini y medir el offset~~ hecho el 23/11 (offset −0,27 mA) | 1.4 | placa | 30 min | [`docs/experimento-consumo.md`](docs/experimento-consumo.md) |
| 3 | Sesiones de consumo desde la batería, sin log: 10 min de reposo en silencio, 10 min con ruido, 10 interacciones contadas | 1.4 | placa + persona | ~40 min | ídem |
| 4 | Cargar el pack y lanzar la descarga completa (`--cada-s 1`) hasta el corte | 1.6 | placa sola | 30 h o más | ídem, sección «Descarga completa» |
| 5 | Falsos positivos por hora con NEO por USB (≥ 2 h de fondo) | 1.1 | placa sola | ≥ 2 h | [`docs/experimento-falsos-positivos.md`](docs/experimento-falsos-positivos.md) |
| 6 | Sesión del flujo completo: 31 frases con «Hola NEO» delante, y la latencia del wake word con ESP-NN (20 intentos) | 1.2, 1.1 | placa + persona | ~40 min | [`docs/experimento-flujo-completo.md`](docs/experimento-flujo-completo.md), [`docs/experimento-latencia-wake.md`](docs/experimento-latencia-wake.md) |
| 7 | Aceleración, Fase 1 (LFM3 frente a gemma4:e2b y qwen2.5:3b) y Fase 3 (TTS) | 1.8 | PC | ~1 día | [`PLAN.md`](docs/metrics/aceleracion_20261030/PLAN.md) |
| 8 | Fusionar la rama de aceleración en `main`; limpiar PRs y ramas viejas | — | PC | 30 min | — |
| 9 | Encapsular NEO (USB accesible), README con los números finales y vídeo | 1.5 | todo | ~1 día | — |

**Cambio del 23/11: sin el log de NEO en el registrador.** NEO está soldado en una placa
perforada y su TX (GPIO43) no llega al D1 Mini, así que el registrador mide corriente y tensión
pero no el estado de NEO. La tabla por estado de 1.4 queda la del 24/10 (a 5 V, con log); desde la
batería se miden sesiones enteras (`consumo.py sesiones`); la descarga no cuenta reinicios; y los
falsos positivos (paso 5) se miden aparte con NEO por USB. Los pasos 5 y 6 no necesitan la
batería: el 6 puede hacerse en el PC mientras la placa descarga, y el 5 antes o después.

---

## Etapa 1 — cierre

### 1.1 Wake word en el dispositivo con métricas publicadas
**Descripción:** wake word "Hola NEO" ejecutándose en el ESP32-S3, reentrenado con dos hablantes.  
**Dependencias:** módulos 4.2 y 4.3 (CNN int8, MFCC 148×40).  
**Criterio de aceptación:**
- Dataset con muestras de dos hablantes, con la partición entrenamiento/validación/prueba documentada.
- Matriz de confusión sobre el conjunto de prueba (clases `hola_neo`, `desconocido`, `silencio`).
- Falsos positivos por hora medidos con audio de fondo continuo (duración de la prueba y tipo de ruido documentados).
- Latencia de detección medida en el dispositivo: fin del enunciado → evento de detección.
- Funcionando en el firmware completo, no solo en el entorno `wake_word_test`.

**Artefactos:** resultados y metodología en `docs/metrics/`. Las métricas en la placa se calculan con `firmware/tools/analizar_log_wake.py` (modos `fp` y `matriz`) a partir de logs grabados con `pio device monitor -e esp32dev`; `platformio.ini` ya pone los filtros `time` y `log2file`.  
**Estado: CASI COMPLETO** (solo faltan los falsos positivos por hora en la placa)

Hecho (2026-10-20/21):
- Reentrenado con dos hablantes (h1, h2) a 0,5/1/2 m y varias orientaciones: 570 hola_neo, 736 desconocido, 200 silencio. Normalización de volumen (c0 relativo) y CMN en entrenamiento y en `inference.cpp`, con paridad verificada (|Δ| < 2e-6). Detalle en `firmware/models/experimentos/2026-10-20/RESUMEN.md`.
- Evaluación fuera de la placa (int8, 302 clips de test): exactitud 95,7 %; con umbral 0,7618, TPR 95,6 % y FP 2/348 (0,6 %); 0 disparos con palabras nunca vistas ("el toque", "noticias").
- Modelo en el firmware completo (`main`, env `esp32dev`) y probado informalmente en la placa con buen resultado.

Hecho (2026-10-23): **latencia de detección medida en la placa** con voz en vivo (h1, 50 cm, de frente; 12 detecciones válidas de 15 intentos con la placa en reposo). Método: env `esp32dev_latencia` (firmware completo + nivel de cada bloque de 16 ms del micrófono) y `firmware/tools/latencia_wake.py`, todo con el reloj de la placa; protocolo en `docs/experimento-latencia-wake.md`, datos en `docs/metrics/latencia_wake_20261023/`.

| Tramo | Mediana | p90 | Rango |
|---|---|---|---|
| **Fin de la frase → wake word confirmado** | **3,33 s** | 3,38 s | 3,31–3,40 s |
| Espera del VAD (fin de la frase → captura) | 0,74 s | 0,77 s | 0,72–0,78 s |
| Inferencia + cola (captura → confirmado) | 2,61 s | 2,61 s | 2,59–2,62 s |

- **La inferencia es el 78 % de la latencia** (MFCC + TFLite, 2,6 s, muy estable). Es lo que hay que optimizar para reaccionar antes, no el VAD.
- La estimación de `analizar_log_wake.py` (captura − 700 ms) da 3,31 s: válida, solo 30 ms por debajo de la medida.
- Detección orientativa en esta corrida: 12/15 (80 %); la tasa de acierto la da la matriz de confusión.
- Descartado reproducir clips del dataset por el altavoz del PC: 0/20 detecciones, porque el altavoz altera el audio (detalle en el protocolo).

Hecho (2026-10-24):
- **Matriz de confusión del conjunto de prueba publicada** en `docs/metrics/wake_word_20261020/`, con figura, umbral, TPR por condición y FP por palabra. Recall int8: hola_neo 97,4 %, desconocido 96,6 %, silencio 87,5 %.
- **Inferencia con ESP-NN:** 0,32–0,40 s, antes 2,6 s. La detección (fin de la frase → confirmado) en el log de la placa es de **1,11 s de mediana** (n = 4, con `servidor/src/benchmark/placa.py`), frente a 3,33 s.
- **Umbral mínimo de ruido en el VAD** (RMS 15): ya no se dispara con cualquier ruido en una sala silenciosa.

Pendiente (requiere la placa y una persona):
- **Falsos positivos por hora en la placa:** ≥ 2 h de fondo realista (TV, charla, ruido de casa). El protocolo y el análisis están listos en `docs/experimento-falsos-positivos.md` (`analizar_log_wake.py fp`). Se miden con NEO por USB (23/11: el log de la descarga no está disponible, ver el plan de cierre). Con 0 FP en 2 h, la cota del 95 % es 1,8 FP/h; para bajar de 1 FP/h hacen falta 3,7 h.
- Repetir `latencia_wake.py` con ESP-NN (20 intentos) para cerrar la latencia medida con n suficiente.
- Opcional: matriz de confusión en la placa (`analizar_log_wake.py matriz`), ~20 intentos por hablante y distancia.

Notas para la documentación:
- `CONF_MINIMAS = 1` en `firmware/src/main.cpp`: basta una detección para activar, no dos seguidas. Las cifras válidas son las de una sola ventana (TPR 95,6 %), no el "TPR² 91,4 %" del RESUMEN.
- Generalización limitada: con un hablante no visto, TPR 71–77 % y FPR 7–11 %. Solo se corrige grabando más hablantes.
- Posición no vista: dejando fuera todos los clips a 2 m, TPR 80 % a esa distancia.

### 1.2 Conversación por voz con el LLM y latencia de punta a punta
**Descripción:** conversación por voz con el LLM a través del servidor Python, midiendo la latencia de punta a punta: wake word, transcripción, respuesta y audio.  
**Dependencias:** 1.1; módulos 2.5 y 3.4; instrumentación descrita en `docs/experimento-latencia.md`.  
**Criterio de aceptación:**
- Flujo completo validado en hardware: wake word → grabación → STT → LLM → TTS → reproducción.
- Latencia desglosada por etapa (detección, transcripción, respuesta del LLM, síntesis, primer audio reproducido) y total, con N interacciones y estadísticos (mediana y p90 como mínimo).

**Artefactos:** datos crudos en `docs/metrics/` (continuación de `latency_data_20260911.json`) y resumen en el README.  
**Estado: EN CURSO** (medidas por separado el 24/10: detección del wake word 1,11 s y respuesta del servidor 8,8 s local / 5,7 s nube de mediana; falta la sesión del flujo completo con wake word y el log de la placa, ya preparada en `docs/experimento-flujo-completo.md`).

Preparado el 24/10 para cerrar 1.2:
- `platformio.ini` graba el monitor con hora (`time`, `log2file`).
- El panel encuentra el log también en `firmware/logs/` (antes la tabla «percibida en la placa» salía vacía) y añade la detección del wake word al informe.
- `src.benchmark.placa` separa la primera pregunta después de cada «Hola NEO» (el flujo completo).
- Falta: una sesión de las 31 frases, cada una con «Hola NEO» delante (~15 min).

Se miden los dos perfiles con el mismo audio: `local` (faster-whisper + Ollama + Piper, sin internet) y `nube` (Groq STT + Groq LLM + edge-tts), con la velocidad de internet en el informe y la calidad del STT (WER, CER, intención correcta). Herramientas y guía en `servidor/benchmark/README.md`:
1. Grabar el corpus (31 frases de `servidor/benchmark/frases.csv`) con la placa, con `GUARDAR_AUDIO_DIR`.
2. `python -m src.benchmark.corpus` empareja grabaciones y frases.
3. `python -m src.benchmark.e2e` mide los dos perfiles.
4. `python -m src.benchmark.placa` mide la latencia percibida en la placa a partir de su log.

Ensayo de la herramienta (21/10, contenedor, voz sintética, LLM simulado): Whisper base con WER 19,6 %, STT 1,27 s y TTS 0,24 s de mediana. No es un resultado del proyecto.

Riesgos: Groq rechaza (403) algunas IPs de Proton VPN, y el banco de pruebas lo detecta antes de medir. `qwen2.5-coder:3b` es un modelo de código; para comparar, `qwen2.5:3b` (`--ollama-model`).

**Primera medición con la placa (21/10, panel frase a frase, 29 frases válidas).** Detalle en `docs/metrics/validacion_20261021/ANALISIS.md`.

| | WER | Intención | Respuesta completa (mediana / p90) |
|---|---|---|---|
| Local | 29 % | 83 % | 6,7 s / 10,0 s (LLM 5,1 s) |
| Nube | 6,5 % | 100 % | 6,1 s / 15,3 s (TTS 2,7 s) |
| Híbrido calculado (Groq + Piper) | | | 3,9 s / 9,0 s |

Hallazgos:
- **El VAD de la placa corta la primera palabra** en 7 de 29 frases, en ambos perfiles. Hace falta pre-roll en el firmware.
- **`qwen2.5-coder:3b` comete errores de hecho**; hay que probar `qwen2.5:3b` y Whisper `small` (probados el 23/10, ver abajo).
- **Faltan datos:** la latencia percibida en la placa (no se encontró su log).
- **Handlers por corregir:** ciudad del clima, euro de El Toque y búsqueda de noticias.

**Segunda medición con la placa (23/10, modelos locales nuevos, 31 frases válidas: 24 preguntas libres y 7 comandos).** Perfil local con Whisper `small` + `qwen2.5:3b` + Piper `es_ES-sharvard-medium`; nube sin cambios. Se grabó en dos tandas con la misma configuración (f01–f10 el 21/10 y f11–c07 el 23/10, tras caerse la red de la VPN) y se combinaron en un solo informe, con un intento por frase y sin transcripciones de eco. Informe y datos en `docs/metrics/validacion_20261023/`.

| | WER | Intención | Preguntas libres (mediana / p90) | Comandos (mediana / p90) |
|---|---|---|---|---|
| Local | 18,5 % | 96,8 % | 7,0 s / 9,5 s (STT 2,5 s, LLM 3,9 s, TTS 0,25 s) | 3,6 s / 5,7 s |
| Nube | 10,8 % | 100 % | 7,2 s / 54,1 s (STT 2,5 s, LLM 2,2 s, TTS 3,4 s) | 5,2 s / 7,7 s |

Hallazgos:
- **Whisper `small` reduce el WER local de 29 % a 18,5 %** y la intención correcta sube de 83 % a 97 %, a cambio de ~1,6 s más de STT. `qwen2.5:3b` responde en 3,9 s frente a 5,1 s de `qwen2.5-coder:3b`.
- **Local y nube empatan en la mediana (7,0 s frente a 7,2 s), pero el local es mucho más estable:** su p90 es 9,5 s; el de la nube, 54 s, por picos de la VPN (STT de Groq de hasta 50 s). En comandos, el local es 1,6 s más rápido.
- **El único comando fallado en local es c05:** Whisper escribe «bitcóin» y el keyword de cripto solo acepta «bitcoin».
- **`qwen2.5:3b` sigue cometiendo errores de hecho**, por ejemplo atribuye *Neuromante* a Neal Stephenson (la nube responde William Gibson).
- **Faltan datos:** la latencia percibida en la placa sigue sin medirse (el log del monitor no estaba disponible), y la medición de red no se combinó entre las dos tandas.

**Tercera medición con la placa (24/10, nueva estrategia de software, 31 frases).** El firmware tiene ESP-NN, VAD con piso de ruido y pre-roll de 300 ms, red bajo demanda y frases pregrabadas. El perfil local habla con Manuel (edge-tts) y deja Piper de respaldo. Detalle en `docs/estrategia-software.md`; informe, datos y comparación en `docs/metrics/validacion_20261024/`.

| | WER (sin tildes) | Intención | Preguntas libres (mediana / p90) | Comandos (mediana / p90) |
|---|---|---|---|---|
| Local | 9,7 % (6,2 %) | 96,8 % | 8,8 s / 9,6 s (STT 2,3 s, LLM 3,7 s, TTS 2,5 s) | 6,2 s / 9,5 s |
| Nube | 4,6 % (3,1 %) | 96,8 % | 5,7 s / 8,0 s (STT 1,7 s, LLM 1,2 s, TTS 2,5 s) | 5,1 s / 6,1 s |

Hallazgos:
- **El pre-roll reduce el WER a la mitad** (local 18,5 → 9,7 %, nube 10,8 → 4,6 %). Las frases con la primera palabra perdida o cambiada bajan de 12 a 3 (local) y de 8 a 2 (nube).
- **Las tildes son 3,5 puntos del WER local** («que» por «qué», «como» por «cómo»…), que al TTS y a la intención no les afectan. El informe ahora da también el WER sin tildes.
- **La voz única cuesta ~2,2 s en el perfil local:** edge-tts tarda 2,5 s y Piper tardaba 0,25 s. Se recuperaría transmitiendo el audio de edge-tts por fragmentos.
- **Wake word en la placa con ESP-NN:** la inferencia pasa de 2,6 s a 0,32–0,40 s, con las mismas puntuaciones (0,98–0,996). Detección estimada en ~1,1 s (antes, 3,33 s medidos); falta medirla con `latencia_wake.py`.
- **Por corregir** (corregido el 25/10):
  - qwen2.5:3b responde en chino en 2 de 24 preguntas → `ask()` repite la pregunta y `ask_stream()` filtra el otro alfabeto.
  - El clima respondía por Ciudad de México por el `.env`; ya está cambiado a La Habana.
  - El Toque no encuentra el euro → lo publica como `ECU`.
  - Las noticias salen sesgadas a criptomonedas → noticias de grandes tecnológicas.

**Cuarta medición con la placa (25/10, gemma4:e2b y respuesta en streaming).** Análisis en `docs/metrics/validacion_gemma4_streaming/ANALISIS.md`. Desde esta sesión el WER se cuenta sin tildes.

| Sesión | WER | Intención | Preguntas libres (mediana) |
|---|---|---|---|
| 11:52, tres variantes en serie | 11,1 % | 97,0 % | gemma 12,8 s (9,9 s sin el sesgo de orden), gemma completa 10,5 s, qwen 9,7 s |
| 13:10, solo gemma, calibración del VAD por percentil y prompt nuevo | **5,1 %** | **100 %** | 18,0 s: el prompt de 409 tokens cuesta ~8 s de primer token |

Hallazgos:
- **La calibración del VAD perdía el inicio de las frases** cuando la persona hablaba justo tras el saludo: su voz entraba en la media del ruido (203 en vez de ~55). Con el percentil 25, los inicios perdidos bajan de 8 a 1.
- **gemma4:e2b reprocesa el system prompt en cada pregunta** (~37 tokens/s en el i5). El perfil local usa ahora un prompt corto de 139 tokens (2,7–3,3 s frente a 8,4–11,6 s); falta medirlo de punta a punta.
- **El streaming adelanta el primer audio ~1,9 s** cuando la respuesta se parte en dos fragmentos; con respuestas de una oración, solo 0,4 s. edge-tts cuesta ~1,9 s fijos por llamada: es la siguiente palanca (reenviar su audio a medida que llega).
- Primer audio → empieza a sonar en la placa: 20 ms; 0 esperas por datos en 5 de 6 respuestas.

Corregido (2026-10-21): `percentile()` de `servidor/scripts/neo_metrics_tool.py` no ordenaba los valores por etapa, por eso los p50/p95 de STT/LLM/TTS de `docs/metrics/README.md` (11/09) no son válidos. Hay que regenerarlos con los logs originales del PC.

### 1.3 Alimentación con batería 18650
**Descripción:** alimentación con batería 18650 sobre placa de prototipo, con el nivel de carga en la OLED.  
**Dependencias:** módulo 1.1 (`display_print`).  
**Criterio de aceptación:**
- El robot arranca y completa una conversación alimentado solo por la batería (sin USB).
- Nivel de carga leído por ADC (divisor resistivo) y mostrado en la OLED; curva tensión → porcentaje documentada.
- Esquema del montaje (carga, protección y regulación a 3V3) documentado.

**Nota:** la PSRAM octal exige un pico de corriente en el arranque (ver Notas de desarrollo); el regulador debe soportarlo sin hundir la línea de 3V3.  
**Estado: COMPLETO (20/11).**
- Montaje final: **3 celdas 18650 en paralelo (1S3P) → TP4056 con protección → MT3608 → pin 5V de NEO.** Funciona sin brownouts en uso normal. Con una sola celda (24/10) el MT3608 no sostenía los 5 V por encima de ~350 mA y el ESP32-S3 se reiniciaba (`rst:0xf`); tres celdas en paralelo dividen por tres la resistencia interna y la tensión de entrada del elevador ya no se hunde en los picos de ~0,8 A.
- Esquema del montaje en [`docs/hardware.md`](docs/hardware.md) y en [`docs/experimento-consumo.md`](docs/experimento-consumo.md). La protección del TP4056 va en el negativo: la masa común es OUT−.
- **Nivel de carga en la OLED: descartado y documentado como limitación.** La tensión de una celda de litio es casi plana entre el 20 % y el 80 %, cambia con la carga y con la temperatura; un divisor resistivo daría un porcentaje poco fiable. NEO no conoce su nivel de batería y la protección del TP4056 corta al final.
- Riesgo a vigilar: al final de la descarga el MT3608 pide más corriente para dar los mismos 5 V; la descarga completa (1.6) dirá si vuelven los brownouts y a qué tensión.

### 1.4 Consumo medido por estado
**Descripción:** consumo medido en cada estado: reposo, escucha activa y conversación.  
**Dependencias:** 1.3.  
**Criterio de aceptación:** corriente media y pico por estado, con el instrumento y el método de medida documentados.  
**Artefactos:** tabla en `docs/metrics/` y en el README.  
**Estado: EN CURSO (medida preliminar el 24/10).** Método: INA219 a la salida del elevador (5 V → pin 5V de NEO), leído por un D1 Mini que también recibe el log de NEO, con un solo reloj. Firmware del registrador en el env `consumo_logger`, análisis con `firmware/tools/consumo.py`, protocolo en `docs/experimento-consumo.md`, datos en `docs/metrics/consumo_20261024_preliminar/`.

Preliminar: una sesión de 5,5 min con batería, 3 conversaciones y 12 turnos de pregunta y respuesta; offset sin restar.

| Estado | Tramos | Tiempo | I media | I p95 | I máx (0,53 ms) | P media |
|---|---|---|---|---|---|---|
| Reposo (pantalla apagada) | 6 | 50 s | **119 mA** | 151 mA | 249 mA | 0,60 W |
| Captura + inferencia del wake word | 5 | 19 s | **137 mA** | 176 mA | 255 mA | 0,69 W |
| Saludo «¡Hola!» | 3 | 5 s | **176 mA** | 401 mA | 711 mA | 0,87 W |
| Escucha activa | 15 | 123 s | **131 mA** | 165 mA | 634 mA | 0,65 W |
| Envío por WiFi | 12 | 16 s | **153 mA** | 216 mA | 408 mA | 0,76 W |
| Espera de la respuesta | 12 | 90 s | **135 mA** | 188 mA | 497 mA | 0,67 W |
| Hablando | 12 | 27 s | **302 mA** | 486 mA | 797 mA | 1,44 W |
| **Agregado reposo / escucha activa / conversación** | | | **124 / 131 / 171 mA** | | 255 / 634 / 797 mA | 0,62 / 0,65 / 0,84 W |

- Hablar es el estado de mayor consumo (2,5 × el reposo) y el único que hunde la tensión del elevador (mín. 4,08 V).
- El reposo ya consume 0,6 W: el ESP32-S3 con WiFi activo no duerme (se ven los beacons del WiFi cada ~100 ms en la traza). Es lo que más pesa en la autonomía.
- El amplificador de clase D mete ruido en los cables de I2C y del log mientras suena; el registrador fecha las líneas por su salto de línea y el análisis usa marcas redundantes para no perder estados.

Pendiente para cerrar 1.4: las sesiones completas del protocolo (offset, 5 arranques, 10 min de reposo en silencio y con ruido, 15 interacciones) con el montaje final y **el INA219 en el lado de la batería** (decidido el 20/11): así mide lo que sale de las celdas, con las pérdidas del elevador, y la autonomía estimada deja de depender de una eficiencia supuesta. El registrador usa desde el 20/11 el rango de ±3,2 A (en la batería los picos pasan de 1,3 A) y `consumo.py analizar` trabaja por defecto con `--lado bateria`. La tabla preliminar (a 5 V) queda como histórico.

**23/11:** montaje en la batería hecho, offset −0,27 mA, NEO en reposo ~178 mA a 3,63 V desde la batería. Sin el log de NEO (ver el plan de cierre), **la tabla por estado se queda la del 24/10** y desde la batería se miden sesiones enteras: reposo en silencio, reposo con ruido y conversación con las interacciones contadas a mano (`consumo.py sesiones`).

**Análisis del 23/11** (`docs/metrics/consumo_20261123/notas.md`): reposo profundo en silencio **133,3 mA** (496 mW), reposo con ruido **145,4 mA** (536 mW), media **140,0 mA a 3,70 V**. En los 10 min con ruido NEO no saludó ninguna vez. Autonomía estimada en reposo: **38,6 h** con los 5400 mAh nominales del pack (3 × 1800 mAh, sin medir), pendiente de la descarga completa. La conversación (3 min, 4 tramos con altavoz) no tiene las interacciones contadas: se repite para el coste por interacción. Con el altavoz, la entrada del elevador cae a 2,71 V.

### 1.5 Documentación y vídeo
**Descripción:** README en inglés, arquitectura, decisiones de diseño, personalidad del prompt, estado actual y limitaciones, y un vídeo corto.  
**Criterio de aceptación:**
- README en inglés actualizado con los resultados de 1.1–1.4. Hoy declara "No battery backup" y "Baseline measurements are pending"; ambas afirmaciones deben corregirse al cerrar 1.2–1.4.
- Secciones de arquitectura, decisiones de diseño y personalidad del prompt del LLM.
- Estado actual y limitaciones, coherentes con este roadmap.
- Vídeo corto de una conversación completa con wake word y batería.

**Estado: EN CURSO, se cierra al final de la Etapa 1** (25/10: README en inglés y en español con guía de instalación desde cero, cableado en `docs/hardware.md`, resultados del 24 y 25/10, personalidad, modos de fallo, CI y guía de contribución; 20/11: batería, OTA y limitaciones actualizadas; faltan los números finales de 1.1–1.8 y el vídeo, con NEO encapsulado).

### 1.6 Autonomía real (antes 2.3)
**Descripción:** autonomía real medida con una descarga completa del pack de 3 celdas.  
**Dependencias:** 1.3 y 1.4 (mismo montaje del INA219).  
**Criterio de aceptación:** descarga completa desde carga llena hasta el corte de la protección, con el perfil de uso documentado y registro de tensión frente a tiempo; comparación con la estimación de 1.4.  
**Herramientas (20/11):** `consumo.py grabar --cada-s 1` (una línea por segundo, para no generar cientos de MB en decenas de horas) y `consumo.py descarga`, que da horas hasta el corte, mAh y Wh entregados, tensión de la batería (sumando la caída en el shunt), reinicios y brownouts con su momento, interacciones y el error de la estimación, con la curva en `descarga.png`. Protocolo en `docs/experimento-consumo.md`.  
**Perfil de uso:** reposo con ruido de casa, que es el uso real casi todo el día; nadie le habla a NEO durante la prueba (sin log, las interacciones no se podrían contar).  
**Estado: PREPARADO** (falta la descarga, ≥ 30 h de reloj).

### 1.7 Actualización por WiFi (OTA)
**Descripción:** actualizar el firmware sin abrir la caja, para dejar NEO encapsulado.  
**Criterio de aceptación:** una subida por WiFi con NEO alimentado por batería; un firmware que no llega a conectar vuelve solo al anterior (rollback); guía de uso.  
**Implementación (20/11), basada en la del smartRele:** ArduinoOTA con contraseña (`NEO_OTA_PASS` en `config_local.h`; sin ella, OTA desactivada), subida por IP (sin mDNS, ver abajo), env `esp32dev_ota` (`upload_protocol = espota`). Diferencias con el smartRele:
- La red de NEO es bajo demanda: OTA escucha mientras hay WiFi (10 min tras arrancar o tras «Hola NEO») y se cierra al apagar la radio.
- Rollback: `verifyRollbackLater()` deja el firmware nuevo pendiente hasta que conecta al WiFi; si se reinicia antes, el bootloader vuelve al anterior.
- Durante la subida la OLED muestra el porcentaje; un error reinicia NEO en el firmware intacto.
- Sin subida desde el navegador: no hace falta para un solo dispositivo.

Firmware: 2,45 MB de los 3,25 MB de cada ranura. Guía en [`docs/ota.md`](docs/ota.md).  
**Estado: COMPLETO (20/11).** Subida por WiFi probada en la placa: OLED con el porcentaje y reinicio en el firmware nuevo. Aprendido en la prueba (en `docs/ota.md` y `docs/hardware.md`): el flasheo por el CH343 falla con la OLED conectada porque su SDA es GPIO46, un pin de arranque; por el USB nativo funciona sin tocar nada. Windows no resolvió `neo.local` (se usa la IP del log) y la subida exige quitar la VPN y estar en la misma red que NEO.

**Corrección del 23/11: OTA sin mDNS.** Con mDNS activo, a NEO le quedaban 7–13 KB de DRAM interna (antes de OTA, ~23 KB): el WebSocket dejaba de responder a los ping del servidor, cortaba el envío del audio (`Corte durante envío de audio`) y no reconectaba, y NEO decía «Mi servidor no responde». Con `ArduinoOTA.setMdnsEnabled(false)` la consulta completa vuelve a funcionar (audio de 86 KB recibido, STT, LLM y TTS). DRAM libre medida en la placa: 21,3 KB al arrancar OTA y 19,0 KB en reposo con el modelo cargado (antes, 12,8 KB). Desde entonces se sube siempre por IP.

### 1.8 Aceleración de la respuesta (Fases 1 y 3 del plan)
**Descripción:** bajar el tiempo hasta que NEO empieza a hablar con el mismo hardware. Del [plan](docs/metrics/aceleracion_20261030/PLAN.md) se ejecutan solo la **Fase 1** (modelo: LFM3 frente a gemma4:e2b y qwen2.5:3b) y la **Fase 3** (TTS); las Fases 2, 4, 5 y 6 pasan al Backlog (decisión del 20/11). La Fase 0 (instrumentación y líneas base) se cerró el 31/10: ruido de medición Δ_AA = 0,24 s, umbral de ganancia 0,49 s.  
**Implementado (20/11):**
- 3.1 `TTS_EDGE_STREAMING=1`: el audio de edge-tts se envía a medida que llega (redecodifica el MP3 acumulado y retiene 100 ms). Test: la decodificación por trozos coincide con la completa (≤ 1 LSB) con trozos irregulares de un MP3 real.
- 3.2 `TTS_PARALELO=2`: el fragmento siguiente se sintetiza mientras se envía el actual, en orden.
- 1.3 `prompt.py --ciegas` / `--puntuar`: CSV barajado sin el modelo para calificar las respuestas a ciegas.

**Estado: PREPARADO** (faltan las mediciones en el PC de referencia y la validación con la placa).

### Cierre parcial de la Entrega 1 (24/10, histórico)

| Punto | Estado | Medido | Falta |
|---|---|---|---|
| 1.1 Wake word | Casi completo | Test int8 95,7 %, TPR 95,6 % / FP 0,6 %; latencia en la placa 3,33 s (p90 3,38 s); con ESP-NN (24/10), inferencia 0,32–0,40 s | FP/hora en la placa (≥ 2 h), matriz de confusión en la placa, repetir la latencia con ESP-NN |
| 1.2 Conversación y latencia | Casi completo | 31 frases con la placa (24/10): local 8,8 s / nube 5,7 s de mediana; WER 9,7 % / 4,6 % (sin tildes 6,2 % / 3,1 %) | Flujo completo con wake word en una sesión, primer audio en la placa |
| 1.3 Batería 18650 | En curso | Conversa sin USB, pero brownout por encima de ~350 mA | Fuente ≥ 1 A a 5 V, nivel de carga en la OLED, esquema |
| 1.4 Consumo por estado | Preliminar | Tabla por estado (1 sesión, 12 turnos) | Sesiones completas del protocolo y autonomía |
| 1.5 Documentación y vídeo | Casi completo | README (inglés y español), cableado, guía desde cero, CI | Vídeo |

---

## Etapa 2

### 2.1 Modo sin conexión
**Descripción:** comandos de voz reconocidos en el propio dispositivo, sin servidor.  
**Dependencias:** 1.1; amplía el modelo del módulo 4.2 con clases de comando y absorbe el antiguo módulo 4.4 (dispatcher de comandos).  
**Criterio de aceptación:**
- Con el WiFi o el servidor caídos, el dispositivo reconoce y ejecuta los comandos locales.
- Matriz de confusión del modelo de comandos publicada en `docs/metrics/`.
- La OLED indica el modo sin conexión.

**Estado: PENDIENTE**

### 2.2 Control por voz del relé ESP-12F
**Descripción:** control del relé ESP-12F por voz, de dos formas: con conexión, por intención del LLM; sin conexión, por comando local.  
**Dependencias:** 2.1 (vía local); clasificador de intenciones del servidor (vía con conexión).  
**Criterio de aceptación:**
- Con conexión: una orden en lenguaje natural produce una intención estructurada del LLM y el relé conmuta.
- Sin conexión: un comando local conmuta el relé sin pasar por el servidor.
- Enlace ESP32-S3 ↔ ESP-12F definido y documentado (protocolo y comportamiento si el ESP-12F no responde).

**Estado: PENDIENTE**

### 2.3 Autonomía real
Movida a la Etapa 1 como [1.6](#16-autonomía-real-antes-23) (20/11): el montaje es el mismo que el de 1.4.

### 2.4 (Opcional) Segundo micrófono con ESP-SR
**Descripción:** segundo micrófono con el procesado de audio (AFE) de ESP-SR, comparando la tasa de acierto con uno y con dos micrófonos.  
**Criterio de aceptación:** tasa de acierto con uno y dos micrófonos medida en las mismas condiciones. El modelo de wake word se valida o se reentrena con el audio procesado por el AFE, ya que su distribución difiere del audio crudo con el que fue entrenado.  
**Estado: OPCIONAL / PENDIENTE**

### 2.5 (Opcional) Reconocimiento facial de dos personas
**Descripción:** reconocimiento facial de dos personas, desactivado por defecto y procesado en el dispositivo sin guardar imágenes.  
**Criterio de aceptación:** desactivado por defecto; inferencia en el dispositivo; solo se persisten embeddings, nunca imágenes; tasa de acierto medida para las dos personas.  
**Estado: OPCIONAL / PENDIENTE**

---

## Riesgos y evaluación de plazos (corte 2026-10-21, histórico)

- Entrega 1 está a dos días. El modelo con dos hablantes ya está en `main`, pero faltan sus métricas en la placa (FP/h requiere horas de reloj), la línea base de latencia, la batería (componentes llegan el 22/10), el consumo y la documentación. Es un plazo muy ajustado.
- El consumo por estado (1.4) puede medirse ya con alimentación USB y un medidor en línea, sin esperar a la batería.
- Entrega 2 está a una semana de la 1 e incluye modo sin conexión (nuevo modelo de comandos), relé ESP-12F (segundo dispositivo y enlace nuevo) y una descarga completa de la batería, que por sí sola consume horas o días de reloj.
- Prioridad recomendada: 1.1 y 1.2 primero, porque son la base de todo lo demás; montar 1.3 cuanto antes y lanzar la descarga de 2.3 en cuanto la batería esté operativa; tratar 2.4 y 2.5 como fuera de alcance salvo que sobre holgura.

---

## Backlog (fuera de las entregas)

- **Temporizador** (antigua Fase 5): handler local en ESP32. PENDIENTE.
- **Fallback a nube** (antigua Fase 6): health check del servidor local con detección de caída en <5 s; clientes Whisper API + Google Cloud TTS con la misma interfaz que los pipelines locales; fallback automático (apagar servidor → el sistema continúa vía nube). PENDIENTE.
- **Robustez y pulido** (antigua Fase 7), en lo no absorbido por las entregas: manejo de errores con feedback visual en OLED, estados claros (escuchando / procesando / hablando / error), gestión de memoria de buffers de audio, watchdog timer, logs estructurados en servidor.
- **Aceleración, Fases 2, 4, 5 y 6** del [plan](docs/metrics/aceleracion_20261030/PLAN.md) (caché de prefijo, STT voraz, runtime de Ollama, firmware): fuera de la Etapa 1 por decisión del 20/11.
- **Nivel de batería:** solo con un medidor de carga (fuel gauge, p. ej. MAX17048), no con un divisor resistivo.
- **Logs por red** para el NEO encapsulado (hoy solo por el puerto serie).
- **Expansión domótica con Arduino Nano** (antigua Fase 8): I2C o UART como expansor de GPIOs. Construir solo ante una necesidad concreta; el relé ESP-12F de la Entrega 2 cubre la primera.

---

## Histórico de fases completadas

### Fase 0 — Preparación del entorno
PlatformIO configurado, ESP32 compilando y flasheando, entorno Python con venv/uv y pytest, repositorio Git con estructura base. Figuraba como EN CURSO en la versión anterior de este documento; las fases posteriores lo presuponen.

### Fase 1 — Módulos base ESP32 (hardware aislado)
| Módulo | Implementación | Estado |
|---|---|---|
| 1.1 OLED SSD1306 | Adafruit_SSD1306 (U8g2 descartada por incompatibilidad con ESP32-S3); `display_print(texto)` | COMPLETADO |
| 1.2 Captura INMP441 | I2S_NUM_0, 16 kHz, mono, 16-bit; `record_audio(duracion_ms) -> buffer` | COMPLETADO |
| 1.3 Reproducción PCM5100A + PAM8403 | I2S_NUM_1; `play_wav(ruta)` desde SPIFFS | COMPLETADO |
| 1.4 WiFi | Reconexión automática, estados en OLED | COMPLETADO |

### Fase 2 — Servidor Python
| Módulo | Implementación final | Estado |
|---|---|---|
| 2.1 STT | Groq Whisper large-v3-turbo, fallback Faster-Whisper local | COMPLETADO |
| 2.2 TTS | edge-tts (es-MX-JorgeNeural, 16 kHz PCM) | COMPLETADO |
| 2.3 LLM | Groq (llama-3.1-8b-instant) | COMPLETADO |
| 2.4 Servidor WebSocket | Modos echo, pipeline y consulta directa JSON | COMPLETADO |
| 2.5 Pipeline STT + LLM + TTS | Primera conversación end-to-end en PC | COMPLETADO |

### Fase 3 — Integración ESP32 ↔ Servidor
| Módulo | Implementación | Estado |
|---|---|---|
| 3.1 Cliente WebSocket | WiFi manager con NVS, portal AP con HTTP, reconexión automática | COMPLETADO |
| 3.2 Audio ESP32 → servidor | VAD con suavizado IIR, máx. 30 s, PCM crudo | COMPLETADO |
| 3.3 Audio servidor → ESP32 | Buffer PSRAM 30 s (fallback SRAM 5 s), reproducción por altavoz | COMPLETADO |
| 3.4 Loop conversacional | Botón BOOT (corta → grabar, larga 1,5 s → consulta directa) | COMPLETADO |

### Fase 4 — Reconocimiento local
| Módulo | Implementación | Estado |
|---|---|---|
| 4.1 Trigger | Botón BOOT (corta → grabar, larga 1,5 s → consulta directa) | COMPLETADO |
| 4.2 Modelo de comandos | CNN int8 embebida, 3 clases (hola_neo, desconocido, silencio), MFCC 148×40, reentrenado con onset alignment | COMPLETADO |
| 4.3 Inferencia TFLite | Validado en la rama `test/wake-word-minimo` y fusionado en `main`; normalización de volumen + CMN desde el 2026-10-20 | COMPLETADO |
| 4.4 Dispatcher de comandos | Absorbido por el entregable 2.1 | — |

### Fase 5 — Handlers de comandos en servidor
| Comando | API externa | Estado |
|---|---|---|
| Clima | OpenWeatherMap | COMPLETADO |
| Tasas de cambio (El Toque) | El Toque API (`/v1/trmi`, tasas CUP) | COMPLETADO |
| Cripto | CoinGecko | COMPLETADO |
| Noticias | NewsAPI (`/v2/everything`, language=es) | COMPLETADO |
| Temporizador | Local en ESP32 | Movido al Backlog |

---

## Estado del código (corte 2026-10-21, histórico; el estado actual está en el plan de cierre)

- `main` contiene el firmware completo con el wake word reentrenado (dos hablantes, umbral 0,7618), WebSocket, streaming de audio y conversación manos libres. La rama `test/wake-word-minimo` ya está fusionada en `main`.
- El problema del task watchdog durante la extracción MFCC no está resuelto, sino evitado: `esp_task_wdt_deinit()` en `firmware/src/main.cpp` desactiva el watchdog de tareas. Debe figurar en las limitaciones.
- Servidor: pipeline STT → intención → handler/LLM → TTS. Proveedores configurables por `.env`: Groq o local (faster-whisper, Ollama) y edge-tts o Piper. Precarga de modelos locales al arrancar.
- Servidor en la nube (Hugging Face Spaces): conserva edge-tts antiguo y la voz de Jorge hasta reconstruirlo; además, su proxy cierra las conexiones WebSocket (ver `docs/metrics/README.md`).
- Experimentos de entrenamiento (`firmware/models/experimentos/`, ~19 MB de `.tflite` y logs) solo en el PC; en el repositorio están los `RESUMEN.md`.

---

## Notas de desarrollo

- Optimizaciones (streaming en tiempo real, wake word, compresión de audio) van después de tener la versión funcional del Módulo 3.4.
- La latencia inicial del loop conversacional puede ser 5-10 segundos. Es aceptable como punto de partida.
- Llevar bitácora en docs/bitacora/ por cada módulo completado.
- **Boot loop sin output de app** (rst TG0WDT/RTCWDT, Saved PC en ROM): sospechar de la alimentación ANTES que del código. La PSRAM octal exige un pico de corriente al bootloader; un cable/puerto malo hunde la línea 3V3 y cuelga la init. Diagnóstico por eliminación: `pio run -e boot_probe -t upload` (demo sin PSRAM). Si ese arranca y los demás no → problema eléctrico.

---

## Decisiones de arquitectura

### 2026-09-01 — Aislamiento de la prueba de inferencia (wake word)

Tras problemas de arranque en el firmware completo (crash o boot loop), se crea la rama `test/wake-word-minimo` con un environment `wake_word_test` en `platformio.ini` que compila solo:
- micrófono (INMP441 via I2S_NUM_0)
- OLED (SSD1306 via I2C)
- MFCC
- Inferencia TFLite Micro
- Modelo wake word embebido

Se eliminan: WiFi, WebSocket, altavoz, trigger, tareas FreeRTOS adicionales y buffer de audio de 30 s. La inferencia corre sincrónicamente en el loop principal (Core 1).

El firmware completo (`main`) se mantiene intacto; una vez validada la detección del wake word con el mínimo hardware, se reintegra al pipeline principal.

**Env:** `pio run -e wake_word_test --target upload`  
**Monitor:** `pio device monitor -e wake_word_test`

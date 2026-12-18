# Cierre de la Etapa 1: pasos con la placa

Guía práctica del [plan de cierre del ROADMAP](../ROADMAP.md#plan-de-cierre-de-la-etapa-1-2011), en orden y con los comandos exactos. Todo lo que no necesitaba la placa quedó hecho el 20/11 (OTA, herramientas de consumo y descarga, streaming de TTS, calificación a ciegas).

Puertos de referencia en este PC: NEO tiene dos USB-C, el **CH343 en COM8** (log serie) y el **USB nativo en COM9** (para flashear: por el CH343 falla con la OLED conectada, ver `hardware.md`); el **D1 Mini (ESP8266) en COM3** (antes COM4). Compruébalos en el Administrador de dispositivos si cambian. El monitor serie se congela dentro de algunas terminales integradas: ábrelo en una ventana de PowerShell aparte.

## Paso 1 — OTA (20 min) — hecho el 20/11

1. Elige una clave y añádela a `firmware/src/config_local.h`:
   ```cpp
   #define NEO_OTA_PASS "tu-clave"
   ```
2. Guarda la misma clave en el PC (una vez; después abre una terminal nueva):
   ```powershell
   setx NEO_OTA_PASS "tu-clave"
   ```
3. Flashea por USB y abre el monitor (desde `firmware/`):
   ```powershell
   pio run -e esp32dev -t upload --upload-port COM9
   ```
   ```powershell
   pio device monitor -e esp32dev --port COM8
   ```
   Debe salir `[OTA] escuchando en <IP>:3232` cuando conecte el WiFi. Anota la IP que muestra.
4. Sin tocar nada, sube el mismo firmware por WiFi (en los 10 min siguientes al arranque):
   ```powershell
   pio run -e esp32dev_ota -t upload
   ```
   La primera vez compila el env entero (~10 min). Añade siempre `--upload-port <IP>` (sin mDNS no hay `neo.local`). La OLED muestra `OTA nn %`, NEO reinicia y en el monitor sale `[OTA] firmware nuevo confirmado en app1`.
5. Repite el paso 4 con NEO alimentado solo por batería. Con eso se cierra 1.7.

Detalle y problemas comunes en [`ota.md`](ota.md).

## Paso 2 — Montaje del INA219 en el lado de la batería (30 min) — hecho el 23/11

```
3 × 18650 → B+/B− del TP4056
TP4056 OUT+ → INA219 Vin+ ;  INA219 Vin− → MT3608 IN+ ;  MT3608 OUT+ → pin 5V de NEO
Masa común: OUT− del TP4056 = GND del MT3608 = GND de NEO = GND del INA219 = G del D1 Mini
INA219: SDA → D2, SCL → D1, VCC → 3V3 del D1 Mini
```

**La masa común es OUT−, no B−**: el interruptor de la protección está en el negativo. NEO sin ningún USB.

**Sin el log de NEO:** NEO está soldado en la placa perforada y su TX (GPIO43) no se puede llevar al D5 del D1 Mini. El registrador mide corriente y tensión, pero no sabe en qué estado está NEO. Por eso las sesiones se miden enteras (paso 3) y los falsos positivos van aparte, por USB (paso 5). La tabla por estado es la del 24/10, cuando el cable sí estaba.

Offset del 23/11 con Vin− suelto: **−0,27 mA** (`logs/consumo/20261123_055916_offset.log`).

## Paso 3 — Sesiones de consumo desde la batería (~40 min, 1.4)

Cada sesión es entera de un solo tipo, así no hace falta el log. Desde `firmware/`, con Ctrl+C al terminar cada una:

1. **Reposo en silencio** (10 min). Empieza cuando NEO lleve **10 min o más sin actividad**, para que tenga el WiFi apagado (reposo profundo), como pasa casi todo el día. Nadie habla.
   ```powershell
   python tools/consumo.py grabar --port COM3 --sesion reposo_silencio
   ```
2. **Reposo con ruido** (10 min): TV o radio a volumen normal, nadie dice «Hola NEO». Incluye las capturas del VAD que no son el wake word.
   ```powershell
   python tools/consumo.py grabar --port COM3 --sesion reposo_ruido
   ```
3. **Conversación** (~15 min): **10 interacciones** completas, **cuéntalas** (las frases del protocolo). Cada una: «Hola NEO» → pregunta → respuesta → silencio hasta que NEO vuelva al reposo. Apunta las que no terminen bien.
   ```powershell
   python tools/consumo.py grabar --port COM3 --sesion conversacion
   ```

Análisis:
```powershell
python tools/consumo.py sesiones --reposo logs/consumo/<fecha>_reposo_silencio.log logs/consumo/<fecha>_reposo_ruido.log --conversacion logs/consumo/<fecha>_conversacion.log --interacciones 10 --offset-ma -0.27 --capacidad-mah <mAh del pack> --salida ../docs/metrics/consumo_<fecha>
```
Da el reposo (mA y mW desde la batería), el coste extra de cada interacción y la autonomía estimada. Apunta las horas de «reposo + 0 interacciones/h»: son la estimación que valida el paso 4.

## Paso 4 — Descarga completa (≥ 30 h, 1.6)

1. Carga el pack del todo y configura Windows para que no se suspenda.
2. Graba con bloques de 1 s:
   ```powershell
   python tools/consumo.py grabar --port COM3 --sesion descarga --cada-s 1
   ```
3. **Nadie le habla a NEO** hasta que la protección corte, así la descarga se compara limpia con el reposo del paso 3. La casa sigue normal (TV, charla, noche).
4. Ctrl+C unos minutos después del corte y analiza:
   ```powershell
   python tools/consumo.py descarga logs/consumo/<fecha>_descarga.log --offset-ma -0.27 --capacidad-mah <mAh del pack> --estimacion-h <horas del paso 3> --salida ../docs/metrics/autonomia_<fecha>
   ```

Sin el log, el informe no cuenta reinicios ni brownouts (saldrán como 0): para saber si los hubo, mira la curva de corriente de `descarga.png` (un reinicio es una caída a cero seguida del pico de arranque de ~2 A).

Mientras descarga, la placa está ocupada: aprovecha para el paso 6 en el PC.

## Paso 5 — Falsos positivos, flujo completo y latencia del wake word (1.1 y 1.2)

Con NEO **por USB en el conector del CH343 (COM8)**, que da a la vez alimentación y log. Ninguna de estas medidas necesita la batería.

- **Falsos positivos por hora** (≥ 2 h): protocolo de [`experimento-falsos-positivos.md`](experimento-falsos-positivos.md), con el monitor en una PowerShell aparte (`pio device monitor -e esp32dev --port COM8`) y `tools/analizar_log_wake.py fp` sobre el log.
- **Flujo completo:** [`experimento-flujo-completo.md`](experimento-flujo-completo.md) (las 31 frases con «Hola NEO» delante).
- **Latencia del wake word con ESP-NN:** [`experimento-latencia-wake.md`](experimento-latencia-wake.md) (20 intentos con el env `esp32dev_latencia`).

## Paso 6 — Aceleración, Fases 1 y 3 (PC, ~1 día, 1.8)

Desde `servidor/`, siguiendo el [PLAN](metrics/aceleracion_20261030/PLAN.md). Cada medición en su propia ejecución:

```powershell
python -m src.benchmark.cache_prefijo --ollama-model lfm3:1.7b-qad-q4_0 --escenarios A,B --turnos 12 --salida logs/cache/lfm3.json
```
```powershell
python -m src.benchmark.prompt --repeticiones 3 --ollama-model lfm3:1.7b-qad-q4_0 --salida logs/prompt_eval/lfm3.json
```
Repite el comando con `gemma4:e2b` y `qwen2.5:3b`. Después genera el CSV a ciegas, rellena la columna `correcta` con si o no y puntúa:
```powershell
python -m src.benchmark.prompt --ciegas logs/prompt_eval/gemma.json logs/prompt_eval/lfm3.json logs/prompt_eval/qwen.json --salida logs/prompt_eval/ciegas.csv
```
```powershell
python -m src.benchmark.prompt --puntuar logs/prompt_eval/ciegas.csv
```
```powershell
python -m src.benchmark.aceleracion medir --prueba p1_lfm3 --variante "lfm3=local,OLLAMA_MODEL=lfm3:1.7b-qad-q4_0"
```
```powershell
python -m src.benchmark.aceleracion comparar p0_a1 p1_lfm3
```
Con el modelo elegido (M\*), la Fase 3:
```powershell
python -m src.benchmark.aceleracion medir --prueba p3_streaming --variante "tts31=local,OLLAMA_MODEL=<M*>,TTS_EDGE_STREAMING=1"
```
```powershell
python -m src.benchmark.aceleracion medir --prueba p3_paralelo --variante "tts32=local,OLLAMA_MODEL=<M*>,TTS_EDGE_STREAMING=1,TTS_PARALELO=2"
```
Compara cada una con la anterior (`comparar`) y anota la decisión en `REGISTRO.md`. Lo que se mantenga se activa en `servidor/.env`.

## Paso 7 — Cierre

1. Fusionar esta rama en `main` y decidir qué hacer con los PRs #1 y #3 y las ramas antiguas (ver `docs/ramas-y-prs.md`).
2. Encapsular NEO con el USB accesible y hacer una subida OTA ya cerrado.
3. README con los números de los pasos 3–6 y vídeo (1.5).

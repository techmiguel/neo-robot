# Cierre de la Etapa 1: pasos con la placa

Guía práctica del [plan de cierre del ROADMAP](../ROADMAP.md#plan-de-cierre-de-la-etapa-1-2011), en orden y con los comandos exactos. Todo lo que no necesitaba la placa quedó hecho el 20/11 (OTA, herramientas de consumo y descarga, streaming de TTS, calificación a ciegas).

Puertos de referencia en este PC: NEO tiene dos USB-C, el **CH343 en COM8** (log serie) y el **USB nativo en COM9** (para flashear: por el CH343 falla con la OLED conectada, ver `hardware.md`); el **D1 Mini (ESP8266) en COM4**. Compruébalos en el Administrador de dispositivos si cambian. El monitor serie se congela dentro de la terminal de la app de Claude: ábrelo en una ventana de PowerShell aparte.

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

## Paso 2 — Montaje del INA219 en el lado de la batería (30 min)

```
3 × 18650 → B+/B− del TP4056
TP4056 OUT+ → INA219 Vin+ ;  INA219 Vin− → MT3608 IN+ ;  MT3608 OUT+ → pin 5V de NEO
Masa común: OUT− del TP4056 = GND del MT3608 = GND de NEO = GND del INA219 = G del D1 Mini
INA219: SDA → D2, SCL → D1, VCC → 3V3 del D1 Mini.   TX de NEO (GPIO43) → D5 del D1 Mini
```

**La masa común es OUT−, no B−**: el interruptor de la protección está en el negativo. Desconecta el USB de NEO.

Reflashea el D1 Mini (ahora mide hasta ±3,2 A) y mide el offset con el cable de Vin− suelto:
```powershell
pio run -e consumo_logger -t upload --upload-port COM4
```
```powershell
python tools/consumo.py grabar --port COM4 --sesion offset
```
(30 s y Ctrl+C)
```powershell
python tools/consumo.py offset logs/consumo/<fecha>_offset.log
```
Apunta el valor (debe ser < 1 mA).

## Paso 3 — Sesiones de consumo (~45 min, 1.4)

Conecta Vin− al MT3608 y graba cada sesión del protocolo, con Ctrl+C al terminar:
```powershell
python tools/consumo.py grabar --port COM4 --sesion arranque
```
Repite el comando con `--sesion reposo_silencio` (10 min), `--sesion reposo_ruido` (10 min, con la TV puesta) y `--sesion conversacion` (las 15 frases de [`experimento-consumo.md`](experimento-consumo.md)). Después:
```powershell
python tools/consumo.py analizar logs/consumo/<fecha>_arranque.log logs/consumo/<fecha>_reposo_silencio.log logs/consumo/<fecha>_reposo_ruido.log logs/consumo/<fecha>_conversacion.log --offset-ma <offset> --capacidad-mah <mAh del pack> --salida ../docs/metrics/consumo_<fecha>
```
Apunta las horas de «reposo + 0 interacciones/h»: son la estimación que valida el paso 4.

## Paso 4 — Descarga completa (≥ 30 h, 1.6 y falsos positivos de 1.1)

1. Carga el pack del todo y configura Windows para que no se suspenda.
2. Graba con bloques de 1 s:
   ```powershell
   python tools/consumo.py grabar --port COM4 --sesion descarga --cada-s 1
   ```
3. **Nadie le habla a NEO** hasta que la protección corte. La casa sigue normal (TV, charla, noche). Si alguien dice «Hola NEO» a propósito, apunta la hora.
4. Ctrl+C unos minutos después del corte y analiza:
   ```powershell
   python tools/consumo.py descarga logs/consumo/<fecha>_descarga.log --offset-ma <offset> --capacidad-mah <mAh del pack> --estimacion-h <horas del paso 3> --salida ../docs/metrics/autonomia_<fecha>
   ```
   ```powershell
   python tools/analizar_log_wake.py fp logs/consumo/<fecha>_descarga.log --json ../docs/metrics/autonomia_<fecha>/falsos_positivos.json
   ```

Mientras descarga, la placa está ocupada: aprovecha para el paso 6 en el PC.

## Paso 5 — Flujo completo y latencia del wake word (~40 min, 1.2 y 1.1)

Con NEO otra vez por USB, siguiendo [`experimento-flujo-completo.md`](experimento-flujo-completo.md) (las 31 frases con «Hola NEO» delante) y [`experimento-latencia-wake.md`](experimento-latencia-wake.md) (20 intentos con el env `esp32dev_latencia`).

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

1. Fusionar esta rama en `main` y decidir qué hacer con los PRs #1 y #3 y las ramas `claude/*` viejas.
2. Encapsular NEO con el USB accesible y hacer una subida OTA ya cerrado.
3. README con los números de los pasos 3–6 y vídeo (1.5).

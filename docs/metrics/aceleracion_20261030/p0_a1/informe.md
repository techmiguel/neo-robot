# Latencia end-to-end y calidad de transcripción — 2026-10-31 13:35

Corpus: 31 audios (24 preguntas libres, 7 comandos), 3 repetición(es), cliente con el ritmo de envío de la placa.

## Configuración

| Perfil | STT | LLM | TTS | Respuesta |
|---|---|---|---|---|
| b0 | local:whisper-small | ollama:gemma4:e2b | edge:es-CU-ManuelNeural | streaming |

## Red

No medida (--sin-red).

El perfil local no usa internet salvo en los comandos; la red solo explica las diferencias del perfil nube.

## Latencia de preguntas libres (STT → LLM → TTS)

Segundos, mediana (p90).

| Métrica | b0 |
|---|---|
| **Empieza a hablar** (desde fin_grabacion) | 13.86 (21.73) |
| End-to-end (subida → respuesta completa) | 17.87 (29.05) |
| Subida del audio | 0.21 (0.22) |
| Primer audio recibido (desde fin_grabacion) | 13.86 (21.73) |
| Respuesta completa (desde fin_grabacion) | 17.66 (28.83) |
| Servidor (pipeline) | 17.66 (28.82) |
| STT | 2.70 (3.46) |
| LLM, primer token | 5.13 (5.69) |
| LLM, primer fragmento para el TTS | 6.23 (7.78) |
| LLM, respuesta completa | 7.54 (8.99) |
| TTS, primer byte del primer fragmento (edge-tts) | 2.89 (6.05) |
| TTS del primer fragmento | 3.76 (12.77) |
| TTS | 7.49 (18.74) |
| Envío de la respuesta | 0.00 (0.00) |
| n | 72 |
| Factor de tiempo real del TTS (mediana) | — |

Con respuesta en streaming, «Empieza a hablar» es la llegada del primer audio y el TTS va del primer al último fragmento, solapado con el LLM: STT + LLM + TTS ya no suman el total, y el factor de tiempo real del TTS no se calcula.

En la placa hay que sumar la espera de silencio del VAD (1.5 s, `VAD_HOLD_MS`) y el WiFi placa↔PC; ver `python -m src.benchmark.placa`.

## LLM (Ollama), preguntas libres

Mediana (p90). «Tokens de prompt procesados» cuenta solo lo que Ollama no tenía en su caché: si es mucho menor que el prompt completo, hay caché de prefijo.

| Métrica | b0 |
|---|---|
| Tokens de prompt procesados | 140.00 (143.00) |
| Prompt (prefill), s | 3.04 (3.61) |
| Prefill, tokens/s | 45.49 (61.26) |
| Tokens generados | 21.00 (27.00) |
| Generación, tokens/s | 8.65 (13.20) |
| Carga del modelo, s | 0.01 (0.02) |

## Latencia de comandos (incluye API externa)

| Métrica | b0 |
|---|---|
| **Empieza a hablar** (desde fin_grabacion) | 9.30 (21.00) |
| End-to-end (subida → respuesta completa) | 10.80 (23.93) |
| Primer audio recibido (desde fin_grabacion) | 9.30 (21.00) |
| Servidor (pipeline) | 10.59 (23.72) |
| STT | 2.76 (3.33) |
| Handler (API externa) | 2.29 (5.58) |
| TTS | 4.91 (15.41) |

## Calidad de la transcripción

WER y CER sobre el corpus completo (errores / palabras o caracteres de referencia); minúsculas, sin puntuación y sin tildes: una palabra que solo difiere en la tilde es un acierto (la ñ se conserva). El WER con tildes es el criterio de los informes anteriores al 25/10.

| Métrica | b0 |
|---|---|
| WER | 5.6 % |
| WER con tildes | 9.7 % |
| CER | 1.3 % |
| Frases exactas | 80.6 % |
| Intención correcta | 100.0 % |
| Latencia STT, mediana | 2.73 s |
| Frases evaluadas | 93 |

Peores transcripciones (b0):

- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f16 (2/4): «¿Cómo funciona un microcontrolador?» → «cómo funciona un micro controlable»
- f16 (2/4): «¿Cómo funciona un microcontrolador?» → «cómo funciona un micro controlable»

## Errores

- b0: 0 de 93 consultas fallaron.

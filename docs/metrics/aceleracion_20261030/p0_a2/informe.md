# Latencia end-to-end y calidad de transcripción — 2026-10-31 18:28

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
| **Empieza a hablar** (desde fin_grabacion) | 13.74 (22.04) |
| End-to-end (subida → respuesta completa) | 19.34 (34.83) |
| Subida del audio | 0.21 (0.23) |
| Primer audio recibido (desde fin_grabacion) | 13.74 (22.04) |
| Respuesta completa (desde fin_grabacion) | 19.12 (34.60) |
| Servidor (pipeline) | 19.11 (34.59) |
| STT | 2.51 (2.74) |
| LLM, primer token | 4.42 (4.99) |
| LLM, primer fragmento para el TTS | 5.67 (6.97) |
| LLM, respuesta completa | 6.75 (8.12) |
| TTS, primer byte del primer fragmento (edge-tts) | 4.05 (10.17) |
| TTS del primer fragmento | 5.21 (13.53) |
| TTS | 10.63 (27.00) |
| Envío de la respuesta | — (—) |
| n | 72 |
| Factor de tiempo real del TTS (mediana) | — |

Con respuesta en streaming, «Empieza a hablar» es la llegada del primer audio y el TTS va del primer al último fragmento, solapado con el LLM: STT + LLM + TTS ya no suman el total, y el factor de tiempo real del TTS no se calcula.

En la placa hay que sumar la espera de silencio del VAD (1.5 s, `VAD_HOLD_MS`) y el WiFi placa↔PC; ver `python -m src.benchmark.placa`.

## LLM (Ollama), preguntas libres

Mediana (p90). «Tokens de prompt procesados» cuenta solo lo que Ollama no tenía en su caché: si es mucho menor que el prompt completo, hay caché de prefijo.

| Métrica | b0 |
|---|---|
| Tokens de prompt procesados | 140.00 (143.00) |
| Prompt (prefill), s | 2.31 (2.90) |
| Prefill, tokens/s | 60.16 (71.01) |
| Tokens generados | 23.00 (28.00) |
| Generación, tokens/s | 9.74 (16.84) |
| Carga del modelo, s | 0.01 (0.02) |

## Latencia de comandos (incluye API externa)

| Métrica | b0 |
|---|---|
| **Empieza a hablar** (desde fin_grabacion) | 17.18 (28.37) |
| End-to-end (subida → respuesta completa) | 18.73 (29.73) |
| Primer audio recibido (desde fin_grabacion) | 17.18 (28.37) |
| Servidor (pipeline) | 18.50 (29.51) |
| STT | 2.46 (2.76) |
| Handler (API externa) | 5.99 (11.72) |
| TTS | 12.71 (19.12) |

## Calidad de la transcripción

WER y CER sobre el corpus completo (errores / palabras o caracteres de referencia); minúsculas, sin puntuación y sin tildes: una palabra que solo difiere en la tilde es un acierto (la ñ se conserva). El WER con tildes es el criterio de los informes anteriores al 25/10.

| Métrica | b0 |
|---|---|
| WER | 5.6 % |
| WER con tildes | 9.7 % |
| CER | 1.3 % |
| Frases exactas | 80.6 % |
| Intención correcta | 100.0 % |
| Latencia STT, mediana | 2.50 s |
| Frases evaluadas | 93 |

Peores transcripciones (b0):

- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f16 (2/4): «¿Cómo funciona un microcontrolador?» → «cómo funciona un micro controlable»
- f16 (2/4): «¿Cómo funciona un microcontrolador?» → «cómo funciona un micro controlable»

## Errores

- b0: 0 de 93 consultas fallaron.

# Validación frase a frase con la placa — 2026-10-31 13:31

Frases: 31 leídas a la placa (24 preguntas libres, 7 comandos); el mismo audio se envía a cada perfil.

## Configuración

| Perfil | STT | LLM | TTS | Respuesta |
|---|---|---|---|---|
| b0 | local:whisper-small | ollama:gemma4:e2b | edge:es-CU-ManuelNeural | streaming |

## Red

- Al empezar: bajada error, subida error, latencia a Groq error, a edge-tts error; salida por ? (?).
- Última medición: bajada 1.2 Mbit/s, subida 0.5 Mbit/s, latencia a Groq 197 ms, a edge-tts 233 ms; salida por US (LAX).

El perfil local no usa internet salvo en los comandos; la red solo explica las diferencias del perfil nube.

## Latencia de preguntas libres (STT → LLM → TTS)

Segundos, mediana (p90).

| Métrica | b0 |
|---|---|
| **Empieza a hablar** (desde fin_grabacion) | 10.66 (18.38) |
| Respuesta completa (desde fin de grabación) | 14.06 (18.52) |
| Primer audio recibido (desde fin_grabacion) | 10.66 (18.38) |
| Servidor (pipeline) | 14.02 (18.39) |
| STT | 2.55 (2.84) |
| LLM, primer token | 4.13 (4.33) |
| LLM, primer fragmento para el TTS | 4.98 (5.64) |
| LLM, respuesta completa | 5.73 (6.25) |
| TTS, primer byte del primer fragmento (edge-tts) | 2.61 (7.49) |
| TTS del primer fragmento | 3.22 (9.71) |
| TTS | 6.53 (9.72) |
| Envío de la respuesta | 0.00 (0.02) |
| n | 24 |
| Factor de tiempo real del TTS (mediana) | — |

Con respuesta en streaming, «Empieza a hablar» es la llegada del primer audio y el TTS va del primer al último fragmento, solapado con el LLM: STT + LLM + TTS ya no suman el total, y el factor de tiempo real del TTS no se calcula.

La latencia percibida en la placa está en la última sección.

## LLM (Ollama), preguntas libres

Mediana (p90). «Tokens de prompt procesados» cuenta solo lo que Ollama no tenía en su caché: si es mucho menor que el prompt completo, hay caché de prefijo.

| Métrica | b0 |
|---|---|
| Tokens de prompt procesados | 140.00 (143.00) |
| Prompt (prefill), s | 2.04 (2.35) |
| Prefill, tokens/s | 67.14 (71.42) |
| Tokens generados | 23.00 (27.00) |
| Generación, tokens/s | 14.06 (18.94) |
| Carga del modelo, s | 0.01 (0.05) |

## Latencia de comandos (incluye API externa)

| Métrica | b0 |
|---|---|
| **Empieza a hablar** (desde fin_grabacion) | 7.48 (16.20) |
| Respuesta completa (desde fin de grabación) | 7.62 (17.68) |
| Primer audio recibido (desde fin_grabacion) | 7.48 (16.20) |
| Servidor (pipeline) | 7.49 (17.54) |
| STT | 2.62 (2.78) |
| Handler (API externa) | 1.37 (2.58) |
| TTS | 3.15 (12.98) |

## Calidad de la transcripción

WER y CER sobre el corpus completo (errores / palabras o caracteres de referencia); minúsculas, sin puntuación y sin tildes: una palabra que solo difiere en la tilde es un acierto (la ñ se conserva). El WER con tildes es el criterio de los informes anteriores al 25/10.

| Métrica | b0 |
|---|---|
| WER | 5.6 % |
| WER con tildes | 9.7 % |
| CER | 1.3 % |
| Frases exactas | 80.6 % |
| Intención correcta | 100.0 % |
| Latencia STT, mediana | 2.58 s |
| Frases evaluadas | 31 |

Peores transcripciones (b0):

- f10 (3/4): «¿Quién fue José Martí?» → «¿Quién fue o se manté?»
- f16 (2/4): «¿Cómo funciona un microcontrolador?» → «cómo funciona un micro controlable»
- f22 (2/5): «¿Quién pintó la Mona Lisa?» → «quien pintó la monaliza»
- f03 (2/6): «¿Por qué el cielo es azul?» → «porque el cielo es azul»
- f14 (1/4): «¿Qué come un colibrí?» → «que gome un colibrí»

## Errores

- b0: 0 de 31 consultas fallaron.

## Latencia percibida en la placa

Desde que la persona deja de hablar hasta que NEO empieza a responder, medida con el log de la placa. Para el perfil que no respondió a la placa es una estimación (percibida real − inicio del audio del que respondió + inicio del audio del otro; el inicio es el primer audio con streaming y la respuesta completa sin él).

Sin datos: el log de la placa no estaba disponible (`pio device monitor -e esp32dev` en firmware/ mientras corre el panel).

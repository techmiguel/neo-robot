Comparación p0_a1 (b0) → p0_a2 (b0), preguntas libres, «Empieza a hablar» (mediana por frase de las repeticiones; 24 frases, n = 72 / 72):

| | Referencia | Nueva | Δ |
|---|---|---|---|
| Mediana | 14.07 | 13.74 | -0.24 (pareada) |
| p90 | 21.73 | 22.04 | +0.32 |
| STT | 2.69 | 2.51 | -0.19 |
| LLM, primer token | 5.14 | 4.47 | -0.67 |
| LLM, primer fragmento | 6.84 | 5.61 | -1.23 |
| TTS, primer byte (edge-tts) | 2.76 | 3.88 | +1.12 |
| TTS del primer fragmento | 3.79 | 5.24 | +1.45 |
| Tokens de prompt procesados | 140 | 140 | +0 |
| Prompt (prefill), s | 3.05 | 2.40 | -0.65 |
| Generación, tokens/s | 8.19 | 9.46 | +1.26 |
| Carga del modelo, s | 0.01 | 0.01 | +0.00 |
| WER (sin tildes) | 5.6% | 5.6% | |
| Intención correcta | 100.0% | 100.0% | |
| Respuestas en alfabeto latino | 100% | 100% | |
| Consultas con error | 0 de 93 | 0 de 93 | |

Mejoran 54% de las frases; |Δ| por frase, p90: 8.29 s.

**Δ_AA = 0.24 s.** Umbral de ganancia para las pruebas siguientes: max(0,2; 2·Δ_AA) = **0.49 s**.
- Medición válida: ruido y carga del modelo dentro de lo esperado.

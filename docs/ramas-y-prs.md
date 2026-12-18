# Revisión de PRs y ramas abiertas (18-12-2026)

Revisión de los PRs #5 y #6 y de las ramas antiguas frente a `main` (`8862ddf`). Para cada una: qué aporta, si
sigue teniendo sentido y qué hacer. No se fusiona ninguna rama con commits de otro autor: lo útil se porta con una
rama nueva desde `main` y `git merge --squash`, en un único commit de techmiguel. No se borra ninguna rama.

Método: `git log main..<rama>` (commits propios y autor), `git merge-tree --write-tree main <rama>` (conflictos),
comparación archivo a archivo con `main` y el último CI de cada rama.

## Resumen

| PR / rama | Delante / detrás de `main` | Autor de los commits propios | Conflictos | Acción |
|---|---|---|---|---|
| #5 `hardware/neo-v2` | 8 / 76 | otro autor | no | **Cerrar** |
| #6 `feature/speaker-dataset-capture` | 1 / 76 | otro autor | sí (1 archivo) | **Cerrar** (superado por `main`) |
| `experiment/inference-acceleration` | 18 / 7 | 11 techmiguel, 7 otro autor | no | **Portar** (prioritario) |
| `docs/perfboard-wiring` | 3 / 7 | otro autor | no | Portar si se monta en placa perforada; si no, dejar |
| `experiment/local-llm-comparison` | 2 / 7 | otro autor | no | Portar junto a la Fase 1 de aceleración; si no, dejar |
| `wip/local-command-model` | 1 / 7 | otro autor | no | Dejar (Etapa 2.1, modo sin conexión) |
| `docs/llm-tool-bench` | 4 / 57 | otro autor | no | Dejar (experimento, no se integra) |
| `experiment/local-stt-llm` | 1 / 64 | otro autor | sí (5 archivos) | Dejar como histórico (superado por `main`) |
| rama del PR #9 | 0 / 1 | — | — | Ya fusionada; se queda |

## Detalle

### PR #5 · `hardware/neo-v2` → cerrar

Las fases 1–6 de NEO v2, derivada del diseño de Home Assistant Voice PE (150 archivos, unas 930 000 líneas por el
proyecto KiCad importado). `hardware/neo-lite/README.md` deja constancia de que la v2 se descartó por coste y la
sustituyó NEO Lite, que ya está en `main`. Fusionarla añadiría un proyecto descartado y casi 1 M de líneas. La rama
se queda como referencia.

### PR #6 · `feature/speaker-dataset-capture` → cerrar

Añade `firmware/tools/capture_dataset_hablantes.py` (hablante, distancia 0,5/1/2 m y orientación frente/90°). `main`
ya tiene ese archivo desde el 20-10 (`aa7f344`, techmiguel) en una versión posterior y más completa (grabación
continua por bloques, las mismas distancias y orientaciones). El PR choca con ese archivo y no aporta nada que
`main` no tenga. Para NE-T4 (más voces) se usa la versión de `main`.

### `experiment/inference-acceleration` → portar (prioritario)

Es el trabajo de octubre y noviembre que nunca llegó a `main`: ninguno de sus 50 archivos coincide con `main`
(24 nuevos, 26 cambiados). Incluye:

- OTA con rollback (`firmware/src/network/ota.*`, `docs/ota.md`) y mDNS desactivado para liberar RAM interna.
- Streaming de edge-tts y síntesis de fragmentos en paralelo (`TTS_EDGE_STREAMING`, `TTS_PARALELO`).
- Medida de consumo en el lado de la batería y análisis de descargas (`firmware/tools/consumo.py` y su test,
  `docs/experimento-consumo.md`, `consumo_logger`).
- Benchmark de aceleración (Fase 0 cerrada el 31-10, puntuación a ciegas) y el plan de cierre de la Etapa 1
  (`docs/cierre-etapa1.md`).

Varias tareas de la guía (NE-T1 falsos positivos, NE-T2 flujo completo, el consumo del ROADMAP) se apoyan en estas
herramientas, así que conviene que estén en `main` antes de medir. Como 7 de los 18 commits son de otro autor, se
porta con `git merge --squash` en una rama nueva (`feat/NE-C2b-aceleracion-ota` o similar). Al portarla hay que:

1. Corregir el CI, que falló en la rama el 02-12: los tests del servidor no encuentran `numpy`
   (`tests/test_tts_streaming.py`) y la compilación de `esp32dev` falla (la rama es anterior a la fijación de
   `espressif32@8.0.0` de `main`, que entra con el merge).
2. Quitar 4 líneas que nombran herramientas de IA (el aviso sobre el monitor serie y las referencias a una rama
   local en `docs/cierre-etapa1.md`) para que pase la comprobación previa al push.
3. Revisar que README y ROADMAP sigan cuadrando con las cifras públicas (los dos se tocan en la rama).
4. Versionar (si sirven) los logs de consumo del 23-11 que solo existen en la copia local de Migue
   (`firmware/logs/consumo/2026112*`).

### `docs/perfboard-wiring` → portar solo si se usa

Plano de cableado de NEO en placa perforada de 7 × 9 cm a una capa (`docs/montaje-placa-perforada.md`, imágenes,
`hardware/placa-perforada/gen_plano.py`). Sin conflictos ni menciones a herramientas de IA. Tiene sentido si el
montaje de la foto y el vídeo (NE-D1) o el encapsulado van en placa perforada; si NEO se queda en protoboard hasta
NEO Lite, se deja la rama.

### `experiment/local-llm-comparison` → portar con la Fase 1, o dejar

Scripts de Windows para descargar LFM3-1.7B, mover los modelos de Ollama a otra unidad y comparar los LLM locales
con el corpus de preguntas libres, y una variable en `.env.example`. Es la herramienta de la Fase 1 de aceleración
(LFM3 frente a los modelos de 2–3 B actuales). Si se porta, va en la misma rama que `experiment/inference-acceleration`.
No nombra herramientas de IA (solo modelos LLM). La copia local de Migue tiene dos `.bat`
sin versionar con nombres parecidos (`descargar_lmf3.bat`, con la errata, y `mover_modelos_ollama.bat`): elegir
una versión y borrar la otra.

### `wip/local-command-model` → dejar

Prepara `Inference` y el dispatcher para un modelo de comandos local (5 archivos de firmware). Es trabajo a medias
de la Etapa 2.1 (modo sin conexión), que todavía no ha empezado. Se retoma desde aquí cuando toque.

### `docs/llm-tool-bench` → dejar

Requisitos y evaluación de LLM locales como agente con herramientas (76 archivos, 65 de resultados). Lleva
`__pycache__` versionado y no lo usa ninguna tarea abierta.
Se deja como experimento; si algún dato sirve, se copia a mano a `docs/`.

### `experiment/local-stt-llm` → dejar como histórico

STT local con faster-whisper y LLM local con Ollama. `main` ya tiene los dos respaldos (`stt/transcriber.py` y
`llm/client.py`) en una versión posterior, y la rama choca con los 5 archivos que toca.

## Orden propuesto

1. Cerrar #5 y #6 con un comentario que enlace este informe.
2. Portar `experiment/inference-acceleration` (+ `experiment/local-llm-comparison`) con el CI en verde, antes de
   NE-T1 y NE-T2.
3. Decidir sobre `docs/perfboard-wiring` al preparar NE-D1.

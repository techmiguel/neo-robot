# Changelog

All notable changes to NEO are listed here. Versions follow [Semantic Versioning](https://semver.org/);
the firmware prints its version at boot (`[sys] NEO 1.0.0`).

## [1.0.0] - 2026-12-18

First tagged release: the state of the breadboard prototype as documented in the README.

### Firmware (ESP32-S3, `esp32dev`)

- Offline wake word "Hola NEO": CNN on MFCC features, TensorFlow Lite Micro int8 (16 KB model)
  with ESP-NN kernels, double confirmation. Measured 0.32–0.40 s per inference and ~1.1 s median
  from the end of "Hola NEO" to the confirmation
  ([data](docs/metrics/latencia_wake_20261023/)).
- Audio: INMP441 microphone over I2S with DC blocker, VAD with 300 ms pre-roll and 30 s limit;
  PCM5100A + PAM8403 output with playback that starts after 256 ms of buffered audio.
- Network: WiFi setup portal (`NEO-Config`), local server first with cloud fallback, WiFi off
  after 10 min idle and CPU at 80 MHz while listening, prerecorded phrases for network errors.
- BOOT button: short press to ask without the wake word.
- Over-the-air updates with rollback (`esp32dev_ota`, [guide](docs/ota.md)), uploaded by IP while
  the network is up; mDNS is off to keep internal RAM for the WebSocket.

### Server (Python)

- STT with Groq Whisper or faster-whisper, keyword intent detection with handlers for weather,
  crypto prices, news and Cuban informal exchange rates, free questions to a local (Ollama) or
  cloud (Groq) LLM, and text-to-speech streamed by fragments (edge-tts audio streamed while it is
  synthesized, fragments synthesized in parallel).
- Benchmark panel and the 31-phrase session measurements under `docs/metrics/`, plus the
  acceleration benchmark with its phase 0 baselines.
- Power tools: battery-side current logging with an INA219 on a separate D1 Mini and per-state
  and full-discharge reports (`firmware/tools/consumo.py`, [protocol](docs/experimento-consumo.md)).

### Model

- Test accuracy 95.7 % (int8, 302 clips, two speakers); 71–77 % detection on unseen speakers in
  leave-one-speaker-out evaluation
  ([summary](firmware/models/experimentos/2026-10-20/RESUMEN.md)).

### Hardware

- Battery power: 3 × 18650 in parallel (1S3P) → TP4056 with protection → MT3608 boost to 5 V;
  NEO runs without USB. No battery gauge.
- NEO Lite: own 31 × 43 mm board, revision C, design only (schematic, layout and fabrication
  files); not manufactured yet. See [hardware/neo-lite](hardware/neo-lite/).

### Not yet measured

- Wake word false positives per hour on the board.
- End-to-end latency of a full session started by the wake word.
- Battery life (full discharge of the pack).

# Design intent

Read by the independent reviewer. Facts the schematic cannot show; keep it short.

- Purpose of the board: NEO Lite, a 31 × 43 mm board for the NEO voice assistant (wake word on the ESP32-S3, audio over WiFi to a server). Replaces the breadboard prototype.
- Supply input (voltage range, source, max current): USB-C VBUS 5 V from a phone charger or PC; F1 1.1 A; TLV1117LV33 to 3V3. Peak measured on the breadboard: ~0.8 A at 5 V while speaking.
- Loads and their currents (motors, relays, LEDs, radios): ESP32-S3 WiFi (TX peaks ~0.35 A at 3V3), MAX98357A from +5V into an 8 Ω 2 W speaker (same as the breadboard; current not measured on this board).
- External connectors and what plugs into them: J1 USB-C (power, native USB console and flashing); J2 SSD1306 OLED (I2C, 3V3); J3 INMP441 microphone module (I2S, 3V3); J4 speaker, bridge-tied output, neither pin to GND.
- Environment (temperature, humidity, mains, battery, enclosure): indoors, room temperature, no mains, no battery on this board; small plastic enclosure.
- Target fab/assembly house and process: JLCPCB, 2 layers, 1.6 mm, SMT assembly on one side; J2–J4 headers soldered by hand.
- Decisions that look wrong but are intentional: no USB-UART bridge (native USB on GPIO19/20, BOOT button for download mode); UART0 and most GPIO left unconnected; GPIO45/46 and GPIO35–37 unconnected on purpose (strapping and octal PSRAM); the module antenna overhangs the board edge; R8 (12 dB gain) not fitted, R7 0 Ω sets 6 dB.

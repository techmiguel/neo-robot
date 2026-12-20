# Design intent

Read by the independent reviewer. Facts the schematic cannot show; keep it short.

- Purpose of the board: compact all-in-one board for the NEO voice assistant (ESP32-S3, I2S microphone, amplifier, OLED, Li-ion charger and fuel gauge), 30 × 51 mm. Designed to be fabricated, but **not ordered for now**; the real build is the devkit on a perfboard.
- Supply input: USB-C VBUS 5 V into the BQ25601 charger; battery 1S3P 18650 (3 × 1800 mAh) off board on J3 (BAT+/BAT−), protected by DW01A + FS8205A; TPS63802 buck-boost from SYS to 3V3.
- Loads: ESP32-S3 WiFi (TX peaks ~0.35 A at 3V3), MAX98357A from SYS (battery voltage, no 5 V rail) into an 8 Ω 2 W speaker.
- External connectors: J1 USB-C (power, native USB console and flashing); J2 speaker (bridge-tied, neither pin to GND); J3 battery; J4 OLED module soldered on top (GND VCC SCL SDA); TP1–TP3 test pads.
- Environment: indoors, room temperature, no mains, lithium battery off board; small plastic enclosure.
- Target fab/assembly: JLCPCB, 4 layers (In1.Cu solid GND plane), 1.6 mm, economic SMT assembly on the top side; J2–J4 soldered by hand.
- Decisions that look wrong but are intentional: audio and I2C on GPIO9–14, 21, 47, 48 (module top row) instead of NEO's pins, so the board can be routed; GPIO3, 45, 46 and 35–37 unconnected on purpose (strapping and octal PSRAM); the module antenna overhangs the bottom edge; the OLED module sits over the charger and buck-boost with ≤ 1.5 mm parts underneath (assumed, not measured); J1 and U4 silkscreen outlines touch the board edge by design.

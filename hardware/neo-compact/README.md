# Placa compacta de NEO — hardware

Placa que lo integra todo para NEO: ESP32-S3-WROOM-1-N16R8, micrófono ICS-43434, OLED SSD1306 soldada a la
placa, amplificador MAX98357A, cargador con power path, protección y medidor para un pack de 3 × 18650 en
paralelo (que va fuera de la placa) y 3,3 V con buck-boost. A la placa solo se conectan el USB-C (carga, flasheo
y consola), la batería por dos pines (BAT+ y BAT−) y el altavoz. Parte del diseño de [NEO Lite](../neo-lite/README.md), que se mantiene aparte.

## Estado

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Selección de componentes, BOM y coste | Entregada: `docs/fase1-componentes.md` (134,58 USD por 5 placas tras la fase 3 con PCB de 2 capas, precios del 19-12-2026; el de 4 capas, pendiente de cotizar) |
| 2 | Esquemático y ERC | Entregada: `docs/fase2-esquematico.md` (ERC 0/0, verificación de netlist OK) |
| 3 | Colocación (lo más compacta posible) | Entregada: `docs/fase3-colocacion.md` (30 × 51 mm, OLED apilada, DRC de colocación limpio) |
| 4 | Ruteo y DRC | Entregada: `docs/fase4-ruteo.md` (4 capas, DRC sin errores de cobre y sin conexiones pendientes; medidas de la OLED supuestas) |
| 5 | Fabricación (Gerber, BOM, CPL) | Pendiente |
| 6 | Revisión y puerta `fab` de kicad-verify | Pendiente |
| 7 | Firmware: entorno de la placa (medidor de batería y estado del cargador) | Pendiente |

## Herramientas

`tools/bom_fase1.py` genera `docs/data/bom_fase1.csv` y el coste del pedido con el buscador de piezas de
NEO Lite (`../neo-lite/tools/jlc_search.py`) y su propia caché (`docs/data/jlc_cache.json`); solo requiere
Python 3. `tools/gen_schematic.py`, `tools/verify_schematic.py` y `tools/gen_footprints.py` generan y
comprueban el esquemático con el motor de NEO Lite (KiCad 10 y `sexpdata`; ver la fase 2). `tools/build_pcb.py`
crea el PCB y coloca las piezas con el Python de KiCad (fase 3), y `tools/route_pcb.py` lo rutea con
Freerouting 2.6.0 y pone los planos de GND (fase 4).

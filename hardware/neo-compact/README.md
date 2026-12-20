# Placa compacta de NEO — hardware

Placa que lo integra todo para NEO: ESP32-S3-WROOM-1-N16R8, micrófono ICS-43434, OLED SSD1306 soldada a la
placa, amplificador MAX98357A, cargador con power path, protección y medidor para un pack de 3 × 18650 en
paralelo (que va fuera de la placa) y 3,3 V con buck-boost. A la placa solo se conectan el USB-C (carga, flasheo
y consola), la batería por dos pines (BAT+ y BAT−) y el altavoz. Parte del diseño de [NEO Lite](../neo-lite/README.md), que se mantiene aparte.

![Placa compacta de NEO, vista isométrica](docs/img/fase5_iso_top.png)

**Por ahora no se pide.** La prueba se hace con el devkit (Freenove ESP32-S3) en una placa perforada
con la batería, y el firmware se escribe para ese montaje. La placa se diseña como si fuera a
fabricarse: archivos para JLCPCB listos en `production/`, coste estimado y puerta `fab` de
kicad-verify (fase 6).

## Estado

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Selección de componentes, BOM y coste | Entregada: `docs/fase1-componentes.md` (estimación: 130,58 USD por 5 placas sin el PCB, más el PCB de 4 capas sin cotizar; ver la fase 6) |
| 2 | Esquemático y ERC | Entregada: `docs/fase2-esquematico.md` (ERC 0/0, verificación de netlist OK) |
| 3 | Colocación (lo más compacta posible) | Entregada: `docs/fase3-colocacion.md` (30 × 51 mm, OLED apilada, DRC de colocación limpio) |
| 4 | Ruteo y DRC | Entregada: `docs/fase4-ruteo.md` (4 capas, DRC sin errores de cobre y sin conexiones pendientes; medidas de la OLED supuestas) |
| 5 | Acabado: serigrafía, vistas 3D de todas las piezas y kicad-verify | Entregada: `docs/fase5-acabado.md` (puerta `dev`) |
| 6 | Paquete de fabricación (Gerber, BOM, CPL), coste y puerta `fab` | Entregada: `docs/fase6-fabricacion.md` (puerta BLOQUEADA por 6 requisitos NOT_VERIFIABLE, que deciden Migue; 0 FAILED) |
| — | Firmware | Para el devkit con placa perforada y batería, no para esta placa |

## Herramientas

`tools/bom_fase1.py` genera `docs/data/bom_fase1.csv` y el coste del pedido con el buscador de piezas de
NEO Lite (`../neo-lite/tools/jlc_search.py`) y su propia caché (`docs/data/jlc_cache.json`); solo requiere
Python 3. `tools/gen_schematic.py`, `tools/verify_schematic.py` y `tools/gen_footprints.py` generan y
comprueban el esquemático con el motor de NEO Lite (KiCad 10 y `sexpdata`; ver la fase 2). `tools/build_pcb.py`
crea el PCB y coloca las piezas con el Python de KiCad (fase 3), y `tools/route_pcb.py` lo rutea con
Freerouting 2.6.0 y pone los planos de GND (fase 4). `tools/gen_models.py` escribe los modelos 3D que la
biblioteca de KiCad no trae, OLED incluida (fase 5).

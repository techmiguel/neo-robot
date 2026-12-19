# Placa compacta de NEO — hardware

Placa que lo integra todo para NEO: ESP32-S3-WROOM-1-N16R8, micrófono ICS-43434, OLED SSD1306 soldada a la
placa, amplificador MAX98357A, cargador con power path, protección y medidor para un pack de 3 × 18650 en
paralelo (que va fuera de la placa) y 3,3 V con buck-boost. A la placa solo se conectan el USB-C (carga, flasheo
y consola), la batería por dos pines (BAT+ y BAT−) y el altavoz. Parte del diseño de [NEO Lite](../neo-lite/README.md), que se mantiene aparte.

## Estado

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Selección de componentes, BOM y coste | Entregada: `docs/fase1-componentes.md` (138,19 USD por 5 placas, precios del 19-12-2026) |
| 2 | Esquemático y ERC | Pendiente |
| 3 | Colocación (lo más compacta posible) | Pendiente |
| 4 | Ruteo y DRC | Pendiente |
| 5 | Fabricación (Gerber, BOM, CPL) | Pendiente |
| 6 | Revisión y puerta `fab` de kicad-verify | Pendiente |
| 7 | Firmware: entorno de la placa (medidor de batería y estado del cargador) | Pendiente |

## Herramientas

`tools/bom_fase1.py` genera `docs/data/bom_fase1.csv` y el coste del pedido con el buscador de piezas de
NEO Lite (`../neo-lite/tools/jlc_search.py`) y su propia caché (`docs/data/jlc_cache.json`); solo requiere
Python 3.

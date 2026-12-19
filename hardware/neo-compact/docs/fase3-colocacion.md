# Placa compacta de NEO — Fase 3: colocación

Placa de **30 × 51 mm**, 2 capas. La disposición es **apilada** (decisión de Migue): el módulo OLED
de 27 × 27 mm va encima de la placa, soldado por su tira de pines, y debajo de él solo hay piezas
bajas. Esta fase coloca las piezas y fija el contorno, las reglas y las clases de neta. El ruteo es
la fase 4.

| Resultado | Valor |
|---|---|
| Contorno | 30 × 51 mm (1530 mm²), esquinas de 1 mm; la antena del módulo sobresale 6,3 mm por el borde inferior |
| Huellas | 61, enlazadas a sus símbolos: 53 SMD en la cara superior (JLCPCB), J2 y J3 THT en la inferior, J4 THT para la OLED, 3 puntos de prueba y 2 taladros |
| DRC de colocación | **Sin solapes de patio ni piezas fuera de la placa**. Quedan 165 conexiones sin rutear (esperado), avisos de serigrafía (se limpian en la fase 5) y `lib_footprint_mismatch` en U4 (vías térmicas agrandadas a propósito, como en NEO Lite) |
| Esquemático | Regenerado con L1 y J2 nuevos: ERC 0/0 y `verify_schematic.py` OK |
| Coste | **134,58 USD** por 5 placas (26,92 por placa), 13 piezas extendidas |
| Imágenes | `docs/img/fase3_render_top.png` y `docs/img/fase3_render_bottom.png` (render de KiCad; L1, U3 y U7 sin modelo 3D) |

Regeneración (el PCB se genera con el Python de KiCad, que necesita `sexpdata`:
`"C:/Program Files/KiCad/10.0/bin/python.exe" -m pip install --user sexpdata`):

```
python3 tools/gen_footprints.py && python3 tools/gen_schematic.py && python3 tools/verify_schematic.py
"C:/Program Files/KiCad/10.0/bin/python.exe" tools/build_pcb.py
kicad-cli pcb drc --severity-all kicad/NEO_Compact.kicad_pcb
```

## 1. Disposición

![Cara superior](img/fase3_render_top.png)

| Zona | Contenido | Criterio |
|---|---|---|
| Bajo la OLED (y 100,5–127,5) | Cargador, protección, medidor, buck-boost, amplificador, micrófono y pull-ups | Solo piezas bajas (§ 3). El flujo de energía va de derecha a izquierda: USB-C → D1 → U1/L1 → protección (centro) → U3 (abajo) |
| Arriba, en el borde | J4 (tira de 4 pines de la OLED) y H1/H2 (M2) en las esquinas superiores del módulo | La tira sigue el orden del módulo: GND, VCC, SCL, SDA de izquierda a derecha. `build_pcb.py` falla si el orden cambia |
| Franja de 3 mm entre la OLED y el ESP32 | TP1 (SYS), TP2 (+3V3), TP3 (GND); R9/R10 (FB); R12/R13 (22 Ω del USB) | Fuera de la OLED: sin límite de altura y accesibles para medir |
| Abajo a la izquierda | U4 (ESP32-S3), girado 180° | La antena sobresale por el borde inferior, lejos de la OLED y del USB-C. Como en NEO Lite, la zona de exclusión queda entera fuera de la placa |
| Columna derecha (10 mm) | J1 (USB-C, hacia el borde derecho), SW2 (BOOT) y SW1 (RESET) | Piezas altas fuera de la OLED. El USB-C queda junto a los pines D−/D+ del módulo y arriba, lejos de la antena |
| Junto a los pines 2-3 del módulo | C12/C13 (3V3), R11/C17 (RC de EN) | Desacoplo frente al pin |
| Cara inferior | J3 (batería, JST XH) bajo la protección y J2 (altavoz, JST PH) bajo el amplificador | Conectores de cable, soldados a mano. Los cables salen por detrás y no roban sitio arriba |

![Cara inferior](img/fase3_render_bottom.png)

## 2. Cambios respecto a la fase 2

| Cambio | Motivo |
|---|---|
| L1 → TDK VLS4012HBX-1R0M (C5159361), 4,0 × 4,0 × **1,20 mm máx.** | La de la fase 1 mide 2,0 mm de alto (modelo de LCSC) y no cabe bajo la OLED. Datos de la ficha de TDK: 6,8 A con un −30 % de L y 5,27 A con 40 °C de subida (máximos), 53 mΩ como máximo; muy por encima de los 2,04 A de carga |
| J2 → JST PH THT vertical (B2B-PH-K-S, C131337), soldado a mano en la cara inferior | El SMD horizontal (10 mm de fondo) no cabía junto al USB-C y los pulsadores. Sale de la BOM de JLCPCB (una extendida menos) |
| J2 y J3 en la cara inferior | Cables por detrás; arriba quedan solo los pulsadores y el USB-C |
| U1 con la huella sin vías térmicas | Las de la huella son de 0,2 mm (suplemento en JLCPCB) y, agrandadas a 0,3/0,6 mm, quedan a menos de 0,15 mm de los pines. Se añaden vías propias en la fase 4 |

Coste: 138,21 → **134,58 USD** (una pieza extendida menos y una bobina más barata).

## 3. Altura bajo la OLED

El módulo queda separado de la placa por el plástico de la tira de pines (2,5 mm en una tira
estándar). Restando lo que sobresale su cara trasera, el límite que usa `build_pcb.py` es
**1,5 mm**, todavía **sin medir** (parámetro `OLED["gap"]`).

| Pieza bajo la OLED | Altura | Fuente |
|---|---|---|
| L1 (TDK VLS4012HBX) | 1,20 mm máx. | Ficha de TDK |
| ICS-43434 | 0,98 mm | Descripción de LCSC |
| FS8205A (SOT-23-6) | 1,5 mm | Modelo 3D de LCSC |
| Resto (QFN, 0402–0805, SOT-23-6, L2 de 2520) | Sin dato comprobado | Encapsulados bajos; los 0805 y SOT-23-6 son los más altos |

Las patas de J2 y J3 atraviesan la placa y asoman por arriba, bajo la OLED: hay que **cortarlas a ras**
después de soldarlas. Si el hueco medido resulta menor que 1,5 mm, se usa una tira con un plástico
más alto o separadores en H1/H2. La placa no cambia.

## 4. Reglas y clases de neta

Reglas de JLCPCB en 2 capas con margen, iguales que en NEO Lite: pista mínima de 0,15 mm,
separación de 0,15 mm, vía de 0,6/0,3 mm y 0,3 mm del cobre al borde.

| Clase | Netas | Pista | Vía |
|---|---|---|---|
| Default | Señales | 0,2 mm | 0,6/0,3 mm |
| Power | VBUS, SYS, BAT, BATN, FET_D, CHG_SW, BB_L1, BB_L2 | 0,8 mm | 0,8/0,4 mm |
| Rail3V3 | +3V3 | 0,5 mm | 0,7/0,35 mm |
| GND | GND | 0,4 mm (planos en la fase 4) | 0,6/0,3 mm |
| Speaker | SPK_P, SPK_N | 0,4 mm | 0,7/0,35 mm |
| USB | USB_DP/DN, ESP_DP/DN | 0,2 mm | 0,6/0,3 mm |

La clase Power lleva la corriente de carga (2,04 A) y los picos de NEO. En los pines de 0,5 mm de
paso (U1, U3) la pista se estrecha al llegar al pin; eso se resuelve en la fase 4.

## 5. Pendiente

Para Migue, antes de la fase 4:

Medido por Migue: placa del módulo de 27 × 27 mm y pantalla de 26 × 15 mm (la ventana de la caja).
Faltan:

1. Medir, en su módulo OLED, la distancia del borde superior a la fila de pines (se supone 1,5 mm).
2. Medir la posición de sus taladros (H1 y H2 se colocaron en las esquinas superiores, a 2,5 mm de los bordes).
3. Medir el hueco bajo el módulo una vez soldado (§ 3).

Para la fase 4 (ruteo):

1. Vías térmicas propias en el pad de U1 (BQ25601) y planos de GND en las dos caras.
2. Lazo SW–L1–C3/C4 del cargador y lazo VIN–L2–VOUT del buck-boost lo más cortos posible.
3. +3V3 desde U3 (bajo la OLED) hasta el pin 2 del módulo por la franja derecha, con C12/C13 en el pin.
4. Pistas anchas de BAT, BATN y P− (GND) entre J3, la protección y el cargador.

Siguen abiertas de las fases anteriores: comparar las huellas locales de U3 y U7 con el dibujo de su
datasheet (hoy coinciden con las de LCSC, que es la misma fuente de la que salen), el corte por
sobrecorriente del DW01A con el FS8205A, el volumen del altavoz sin 5 V y el micrófono nuevo frente
al modelo de wake word.

La comprobación de las huellas de biblioteca contra las de LCSC (`../neo-lite/tools/compare_fp.py`)
da desviaciones de centros por debajo de 0,04 mm en U1, U2 y los conectores. En Q1 son 0,21 mm, por
el pad más largo de KiCad, y en L2 0,25 mm, porque la huella genérica 1008 es más ancha. En U6 la
diferencia de 0,4 mm está en el anillo de GND del puerto, que LCSC dibuja en cuatro trozos; sus
pads de señal coinciden a 0,08 mm.

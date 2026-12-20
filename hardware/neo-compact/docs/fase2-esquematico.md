# Placa compacta de NEO — Fase 2: esquemático

El esquemático completo cabe en una hoja A2, en KiCad 10. Cada pieza montada sale de la BOM de la
fase 1. Hay tres cambios, explicados en el § 4: los valores del divisor de 3,3 V, una resistencia
de pull-up más y un coste 0,02 USD mayor.

| Resultado | Valor |
|---|---|
| Componentes | 61: 54 montados por JLCPCB, 2 conectores soldados a mano (J3 batería, J4 OLED), 3 puntos de prueba y 2 taladros |
| Netas | 44 con nombre; 34 pines marcados como sin conexión |
| ERC | **0 errores, 0 avisos**, con todas las severidades |
| `verify_schematic.py` | **OK**: 206 pines conectados comprobados contra la descripción, 104 reglas eléctricas, BOM = fase 1 |
| PDF | `docs/esquematico_neo_compact.pdf` |
| Netlist | `docs/data/netlist_neo_compact.net` (para revisar en el diff y para la fase 3) |

## 1. Método y regeneración

Se aplica el método de NEO Lite (`../neo-lite/docs/fase2-esquematico.md`, § 1) con el mismo motor:
`tools/gen_schematic.py` importa el de NEO Lite y solo describe este circuito. Cada pin recibe un
tramo corto de hilo con una etiqueta, así que la conectividad se lee en el script, y el generador
falla si dos netas comparten un punto. El esquemático no se edita a mano.

```
python3 tools/gen_footprints.py       # kicad/lib/NEO_Compact.pretty (necesita red; ya está en el repo)
python3 tools/gen_schematic.py        # kicad/NEO_Compact.kicad_sch, biblioteca local y docs/data/intent_schematic.json
kicad-cli sch erc --severity-all kicad/NEO_Compact.kicad_sch
python3 tools/verify_schematic.py     # netlist = descripción + reglas eléctricas + BOM de la fase 1
kicad-cli sch export pdf -o docs/esquematico_neo_compact.pdf kicad/NEO_Compact.kicad_sch
kicad-cli sch export netlist -o docs/data/netlist_neo_compact.net kicad/NEO_Compact.kicad_sch
```

Requisitos: KiCad 10 (`kicad-cli` en el PATH y las variables `KICAD10_SYMBOL_DIR` y
`KICAD10_FOOTPRINT_DIR`; en Windows, `C:/Program Files/KiCad/10.0/share/kicad/symbols` y `.../footprints`)
y Python 3 con `sexpdata`. Dos ejecuciones seguidas del generador dan archivos idénticos.

`verify_schematic.py` reutiliza la lectura de netlist de NEO Lite y comprueba lo siguiente:

1. Cada pin está en la neta descrita y los pines sin conexión siguen libres.
2. Ninguna neta con nombre tiene un solo pin.
3. Todas las huellas existen (biblioteca de KiCad o la local).
4. Las piezas montadas y sus códigos LCSC coinciden exactamente con `tools/bom_fase1.py`.
5. Las reglas eléctricas: el mapa de pines del ESP32-S3, que GPIO45/46 y GPIO35–37 queden libres y
   que no exista un raíl de 5 V. Además, el cableado de cada bloque (§ 3) y que el divisor dé
   3,3 V ± 0,1 V con R10 ≤ 100 kΩ.

Comprobé que detecta un error introducido a propósito: con S2 del FS8205A cambiado a `BATN` en la
descripción, informa `Q1.3: neta GND, se esperaba BATN`.

## 2. Símbolos y huellas

Los pines de cada integrado nuevo se contrastaron con dos fuentes: el datasheet y la biblioteca que
LCSC asocia a la pieza (API de EasyEDA). En los que KiCad ya trae, su símbolo coincide pin a pin con
el de LCSC.

| Pieza | Símbolo | Huella |
|---|---|---|
| BQ25601 | KiCad `Battery_Management:BQ25601` | KiCad `Texas_RTW_WQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm` (vías térmicas en la fase 4) |
| DW01A | KiCad `Battery_Management:DW01A` (pin 2 se llama CS; en LCSC, VM) | KiCad `SOT-23-6` |
| ICS-43434 | KiCad `Sensor_Audio:ICS-43434` | KiCad `InvenSense_ICS-43434-6_3.5x2.65mm` |
| TPS63802 | **Local**, de la Tabla 7-1 del datasheet (SLVSEU9D) | **Local**, pads de LCSC C2845237 (VSON-10 3 × 2 mm) |
| MAX17048 | **Local**, de la biblioteca de LCSC (TDFN-8 + pad expuesto) | **Local**, pads de LCSC C2682616 |
| FS8205A | **Local**, de la biblioteca de LCSC (S1, D, S2, G2, D, G1) | KiCad `SOT-23-6` |
| L1 (1 µH) | KiCad `Device:L` | **Local**, pads de LCSC C5159361 (TDK VLS4012HBX, 4 × 4 mm; cambiada en la fase 3) |
| MAX98357A | Copia local de NEO Lite (pin 17 pasivo) | KiCad `TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm` |

Las huellas locales salen de `tools/gen_footprints.py`: solo pads, contorno, patio y marca del
pin 1. Antes de fabricar hay que compararlas con el dibujo del encapsulado de cada datasheet
(pendiente para la fase 3).

## 3. Bloques

### 3.1 Entrada USB-C

Es la de NEO Lite sin el LDO ni el fusible: J1, R1/R2 de 5,1 kΩ en CC1/CC2, D1 (USBLC6) en D+, D−
y VBUS, y R12/R13 de 22 Ω hacia GPIO20/GPIO19. La descarga del firmware y la consola van por el
USB-Serial-JTAG del ESP32-S3. No lleva fusible porque la carga pide hasta 2,4 A.

### 3.2 Cargador con power path (BQ25601)

**Concepto.** Un cargador sencillo pone la batería directamente sobre el circuito. Con la batería
vacía, NEO no arrancaría hasta que se cargara un poco. Este cargador separa dos raíles: **SYS**,
que alimenta a NEO, y **BAT**, la batería, unidos por un transistor interno (BATFET). Con USB, SYS
se mantiene al menos a 3,5 V aunque la batería esté vacía. Sin USB, el BATFET conecta la batería
a SYS. La consecuencia práctica es que NEO funciona enchufado desde el primer segundo y que la
batería se carga con lo que NEO no consume.

| Pin | Conexión | Por qué (datasheet SLUSCK5A) |
|---|---|---|
| VBUS, VAC | VBUS, C1 de 1 µF | VAC debe ir unido a VBUS |
| PMID | C2 de 10 µF | Condensador de PMID a GND |
| SW, BTST | L1 de 1 µH a SYS; C6 de 47 nF de BTST a SW | Convertidor reductor interno |
| SYS | C3, C4 de 10 µF | Raíl de NEO |
| BAT | C5 de 10 µF junto al pin | Lo pide el datasheet |
| REGN | C7 de 4,7 µF, 10 V | Lo pide el datasheet |
| TS | 10 k de REGN a TS y 10 k de TS a GND | El pack no tiene termistor |
| PSEL | R5 de 10 k a GND | Límite de entrada de 2,4 A (alto = 500 mA) |
| CE | GND | Carga siempre habilitada |
| STAT | LED rojo D2 + R6 de 2,2 k desde SYS | STAT es de drenador abierto: baja mientras carga |
| SDA, SCL | Bus I2C (0x6B) | El firmware puede leer el estado y cambiar la corriente |
| INT | GPIO4 con pull-up R19 de 10 k | Avisos del cargador (pulsos de drenador abierto) |
| QON, PG, NC | Sin conexión | QON lleva un pull-up interno de 200 k |

Sin firmware, el cargador arranca en modo por defecto: 2,04 A, 4,208 V y temporizador de 10 h.
El datasheet admite 3,0 A de descarga continua por el BATFET (IBATOP, condiciones recomendadas).
Ese es el margen para los picos de NEO hablando (riesgo 3 de la fase 1). Queda por confirmar con la
medida de corriente en la fase 6.

### 3.3 Protección del pack (DW01A + FS8205A)

**Concepto.** El cargador cuida la carga, pero no protege a la batería de un cortocircuito ni de
una descarga hasta 0 V. El DW01A vigila la tensión de la celda y la corriente. Si algo va mal, abre
uno de los dos MOSFET del FS8205A, que están en serie con el **negativo** de la batería. Por eso
hay dos «tierras»:

- `BATN`: el negativo real de las celdas (pin 2 de J3).
- `GND`: la masa de toda la placa (P−). Entre las dos están los dos MOSFET.

Q1A (G1 ← OD) corta la descarga y Q1B (G2 ← OC) corta la carga. Sus drenadores están unidos dentro
del encapsulado (`FET_D`). El DW01A se alimenta de BAT a través del filtro R7 (100 Ω) y C8 (100 nF)
contra `BATN`. Mide la corriente por la caída en los MOSFET a través de R8 (1 kΩ) desde P−. Es la
aplicación típica de este par, la misma que lleva el módulo con TP4056 de la protoboard.

**Error común:** conectar el negativo de las celdas a GND de la placa. Si se hace, la protección
queda puenteada y no actúa nunca. El negativo solo debe ir a J3.2.

### 3.4 3,3 V con buck-boost (TPS63802)

**Concepto.** La batería va de 4,2 V (llena) a unos 3,0 V (vacía) y el ESP32-S3 necesita 3,3 V. Un
regulador lineal (LDO) solo puede **bajar** tensión: con la batería por debajo de unos 3,5 V, la
salida caería. Un buck-boost baja la tensión cuando la entrada es mayor y la sube cuando es menor,
así que da 3,3 V estables durante toda la descarga.

- VIN y EN a SYS (siempre encendido), MODE a GND (ahorro de energía en reposo), PG sin usar.
- L2 de 0,47 µH entre L1 y L2, C9 de 10 µF en la entrada y C10/C11 de 22 µF en la salida.
- Divisor de FB: VOUT = 0,5 V × (1 + R9/R10) = 0,5 × (1 + 56/10) = **3,30 V**. La ecuación 3 del
  datasheet limita R10 a 100 kΩ como máximo.

### 3.5 ESP32-S3, audio, micrófono y OLED

- **ESP32-S3-WROOM-1-N16R8**: igual que NEO Lite (EN con RC de 10 kΩ / 1 µF, pulsadores RESET y
  BOOT, C12/C13 junto a 3V3). Nuevos: GPIO4 (INT del cargador) y GPIO5 (ALRT del medidor). La fase 4
  movió el audio y el I2C a la fila superior del módulo (GPIO9–14, 21, 47, 48) para poder rutearlos;
  ver `fase4-ruteo.md`, § 2.
- **MAX98357A** alimentado desde **SYS** (admite 2,5–5,5 V), con la configuración de NEO Lite:
  SD_MODE por 470 k a 3V3 (mezcla L+R) y GAIN_SLOT a VDD (6 dB). Al no haber raíl de 5 V, la
  potencia será menor que en la protoboard: el cálculo queda para la fase 6 (riesgo 4).
- **ICS-43434** con LR a GND (canal izquierdo, como el INMP441) y C15 de 100 nF junto a VDD.
- **OLED**: J4 de 4 pines (GND, VCC, SCL, SDA). Es el orden del módulo de 0,96" de Migue, de
  izquierda a derecha con la pantalla de frente (comprobado en el módulo; algunos traen VCC y GND
  intercambiados).
- **I2C compartido**: OLED (0x3C), MAX17048 (0x36) y BQ25601 (0x6B), sin colisiones. Pull-ups
  R17/R18 de 4,7 kΩ.
- **MAX17048**: CELL y VDD a BAT, CTG y QSTRT a GND (conexión que recomienda Maxim; el datasheet no se pudo descargar aquí y
  queda por contrastar en la fase 3), ALRT a GPIO5
  con pull-up de 10 kΩ. Mide entre BAT y GND, así que incluye la caída de los MOSFET de
  protección (unos pocos mΩ por la corriente de NEO).

| GPIO | Señal | Origen |
|---|---|---|
| 13, 12, 14 | MIC_WS, MIC_SCK, MIC_SD | Fase 4 (antes 1, 3, 14, como la protoboard) |
| 21, 47, 48 | SPK_BCLK, SPK_LRCK, SPK_DIN | Fase 4 (antes 21, 47, 41, como la protoboard) |
| 11 | AMP_SD | Fase 4 (antes 40, como NEO Lite) |
| 10, 9 | I2C_SDA, I2C_SCL | Fase 4 (antes 2 y 42, como NEO Lite) |
| 4, 5 | CHG_INT, GAUGE_ALRT | Nuevo |
| 0 | BOOT (pulsador) | NEO |
| 19, 20 | USB D−, D+ | NEO |

## 4. Cambios respecto a la fase 1

| Cambio | Motivo |
|---|---|
| R9 = 56 kΩ (C25796, preferida) y R10 = 10 kΩ (C25744, básica) | Valores definitivos del divisor. Los de la tabla de TI (511 k / 91 k) son extendidas y sumarían 6,14 USD de tarifa. Con la misma relación de 5,6 la salida es la misma; a cambio, el divisor consume 50 µA en vez de 5,5 µA, que en NEO (siempre escuchando, del orden de 100 mA) no se nota |
| R19, pull-up de 10 kΩ en INT del cargador | INT es de drenador abierto; sin pull-up el GPIO4 quedaría flotando |
| Coste: 138,21 USD (27,64 por placa) | +0,02 USD (R19: la pieza y 10 juntas en 5 placas). Siguen siendo 14 extendidas |

## 5. Pendiente para la fase 3 (colocación)

1. Comparar las tres huellas locales con el dibujo de cada datasheet, y la del BQ25601 con la de LCSC.
   Contrastar las conexiones del MAX17048 (CTG, QSTRT, pad expuesto) con su datasheet.
2. Reglas de colocación: C5 junto al pin BAT, C7 junto a REGN, el lazo SW–L1–C3/C4 lo más corto
   posible, L2 y C10/C11 pegados al TPS63802, la antena del módulo fuera del borde y sin la OLED
   encima, el agujero del micrófono bajo U6 y las pistas de la batería (P−, BATN, BAT) anchas.
3. Riesgos que siguen abiertos de la fase 1: sobrecorriente del DW01A con el FS8205A (falta el
   datasheet del FS8205A), volumen del altavoz a la tensión de la batería y el cambio de micrófono
   frente al modelo de wake word.

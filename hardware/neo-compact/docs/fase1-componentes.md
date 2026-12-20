# Placa compacta de NEO — Fase 1: componentes y coste

Selección de componentes de la placa compacta, con stock y precio de JLCPCB del 19-12-2026
(`tools/bom_fase1.py`, BOM en `data/bom_fase1.csv`). Parte de NEO Lite (revisión C): se reutilizan el
módulo ESP32-S3, la entrada USB-C con su protección y el amplificador; lo nuevo es el micrófono, la OLED,
la alimentación por batería y el medidor de carga.

## 1. Requisitos (decisiones de Migue, 19-12-2026)

| Requisito | Decisión |
|---|---|
| Qué va en la placa | Todo: ESP32-S3, micrófono, OLED, amplificador, cargador, protección, 3,3 V y medidor de batería |
| Batería | 3 × 18650 de 1800 mAh en paralelo (1S3P, 5,4 Ah), como el montaje actual. **Fuera del PCB**: la placa solo lleva dos pines, BAT+ y BAT− (19-12-2026) |
| OLED | Módulo SSD1306 de 0,96" soldado por sus 4 pines a la placa |
| Tamaño | Lo más compacta posible. Como el pack va aparte, el tamaño lo marcan el módulo ESP32-S3 y el módulo OLED |
| Conexiones fuera de la placa | USB-C (carga, flasheo y consola), batería y altavoz. Sin pines de flasheo: la ROM del ESP32-S3 entra en modo descarga por el USB nativo aunque la flash esté vacía. Pulsadores BOOT y RESET para recuperar la placa |

## 2. Arquitectura de alimentación

```
USB-C 5 V ─► D1 (ESD) ─► U1 BQ25601 ──► SYS (3,5–4,2 V) ─┬─► U3 TPS63802 ─► 3V3 ─► ESP32-S3, micrófono, OLED, U7
                         cargador 2 A        │           └─► U5 MAX98357A (VDD 2,5–5,5 V) ─► altavoz
                         con power path      │
                                             └─► BAT ─► U2 DW01A + Q1 FS8205A ─► J3 ─► 3 × 18650 en paralelo
                                                                                    U7 MAX17048 mide la celda
```

Diferencias con el montaje de la protoboard (TP4056 → MT3608 a 5 V → regulador de 3,3 V):

- **Sin elevador a 5 V.** El MAX98357A admite de 2,5 a 5,5 V, así que se alimenta directamente de SYS.
  El MT3608 era el que hundía la tensión en los picos (los brownouts del 24-10 con una celda).
- **3,3 V con buck-boost.** El TPS63802 da 3,3 V tanto con la celda llena (4,2 V, baja la tensión) como
  casi vacía (3,0 V, la sube). Un regulador lineal (LDO) dejaría de regular por debajo de unos 3,5 V.
- **Power path.** Con USB conectado, el BQ25601 alimenta SYS desde el USB (con al menos 3,5 V) y carga la
  batería con lo que sobra: NEO funciona mientras carga, aunque la batería esté vacía. El TP4056 no hace
  esto.
- **Nivel de batería.** El MAX17048 estima el porcentaje con un modelo de la celda (ModelGauge), no con un
  divisor resistivo. Resuelve la limitación «No battery gauge» del README.

## 3. Componentes por bloque

| Bloque | Pieza | LCSC | Por qué |
|---|---|---|---|
| USB-C | HRO TYPE-C-31-M-12, 5,1 kΩ en CC1/CC2, USBLC6-2SC6 | C165948, C25905, C7519 | Igual que NEO Lite (fase 6). Se quitan el LDO TLV1117 y el fusible de 1,1 A: la carga pide hasta 2,4 A |
| Cargador | **BQ25601** (TI) | C468236 | Conmutado (se calienta poco a 2 A), 3 A, power path NVDC, I2C. **Carga solo sin firmware**: tras el arranque está en modo por defecto con ICHG = 2,04 A, 4,208 V y temporizador de 10 h (datasheet SLUSCK5A, § 9.3.5.1 y REG02). El firmware puede leer el estado y cambiar la corriente por I2C |
| | Inductor 1 µH (TDK VLS4012HBX desde la fase 3; antes C325988) | C5159361 | La saturación debe superar ICHG más la mitad del rizado (§ 10.2.2.1). La fase 3 la cambió por una de 1,2 mm de alto para que quepa bajo la OLED |
| | TS con 10 k + 10 k | C25744 | El pack no tiene termistor; el datasheet indica este divisor cuando TS no se usa |
| | PSEL a GND | C25744 | Límite de entrada de 2,4 A (alto = 500 mA, Tabla 9-1) |
| Protección del pack | DW01A + FS8205A | C351410, C2830320 | Protección clásica de 1S (sobrecarga, sobredescarga, sobrecorriente) para las tres celdas a la vez |
| 3,3 V | **TPS63802** (TI) | C2845237 | Buck-boost de 2 A a 3,3 V con VIN ≥ 2,3 V, IQ de 11 µA (importa en reposo), inductor de 0,47 µH (datasheet SLVSEU9D) |
| Procesador | ESP32-S3-WROOM-1-N16R8 | C2913202 | Igual que NEO Lite: 16 MB de flash, 8 MB de PSRAM, antena fuera del borde |
| Audio | MAX98357A | C910544 | Igual que NEO Lite, alimentado desde SYS en vez de 5 V |
| Micrófono | **ICS-43434** (TDK) | C5656610 | Sucesor del INMP441 (descatalogado), mismo bus I2S. Puerto inferior: agujero en el PCB |
| Medidor | **MAX17048G+T10** | C2682616 | Fuel gauge de 1S por I2C, sin perfil de celda que calibrar |
| OLED | Módulo SSD1306 0,96" | — | Soldado a mano por sus 4 pines; comparte el I2C con el cargador y el medidor |
| Conectores | JST PH 2P SMD (altavoz), JST XH 2P THT 3 A (batería: BAT+ y BAT−) | C54582899, C158012 | Los dos pines de la batería van en un XH: tiene polaridad (no se puede enchufar al revés, que con litio es peligroso) y aguanta los picos (carga de 2 A más consumo). El PH basta para el altavoz |

## 4. Coste (5 placas, PCBA económico, una cara)

| Concepto | USD |
|---|---|
| PCB 2 capas, 5 uds (estimación, ≤ 100 × 100 mm) | 4,00 |
| Puesta en marcha y plantilla | 9,71 |
| 14 piezas extendidas × 3,07 | 42,98 |
| 1205 juntas × 0,0016 | 1,93 |
| Piezas | 79,60 |
| **Total sin envío ni impuestos** | **138,21 (27,64 por placa)** |

Cifras actualizadas en la fase 2: valores del divisor de 3,3 V y R19 (pull-up de INT); ver
`fase2-esquematico.md`, § 4. La fase 3 lo baja a **134,58 USD** (L1 de 1,2 mm de alto y J2 soldado a mano);
ver `fase3-colocacion.md`, § 2. La fase 4 pasa la placa a 4 capas, así que el PCB costaría algo
más. El diseño es demostrativo y no se fabrica por ahora: la cifra queda como estimación.

Las piezas más caras: ESP32-S3 (27,10 las 5), ICS-43434 (21,14), MAX17048 (9,51), MAX98357A (6,20),
BQ25601 (5,38) y TPS63802 (4,77). Todas con stock de sobra (la más justa, el ICS-43434: 4893 uds.).
NEO Lite cuesta 81,94: la diferencia son las 5 piezas extendidas nuevas y el micrófono.

Alternativas evaluadas (no entran en la BOM):

| Cambio | LCSC | Lectura |
|---|---|---|
| U1 → ETA6003 | C5455585 | Conmutado 2 A con power path, sin I2C; más barato, datasheet más pobre |
| U1 → BQ24074 | C54313 | Lineal 1,5 A con power path; más simple, pero unos 2 W de calor a 1,5 A |
| U7 → CW2015 | C881838 | Más barato; necesita el perfil de la celda |
| U3 → TPS63020 | C15483 | 4 A de pico, encapsulado más grande; el TPS63802 ya da 2 A |

## 5. Riesgos y preguntas para la fase 2

1. **Micrófono distinto.** El modelo de wake word se entrenó con audio del INMP441. Con el ICS-43434 hay
   que repetir la evaluación y, si baja la detección, reentrenar con clips grabados en la placa nueva.
2. **Tiempo de carga.** Con 3 celdas de 1800 mAh (5,4 Ah), a 2,04 A son unas 2,6 h de corriente constante más
   la fase de tensión constante (0,38 C por celda, dentro de lo normal para una 18650). Con un puerto USB de PC (unos 500 mA) la carga es mucho más
   lenta y el temporizador de 10 h la cortaría: el firmware puede alargarlo o desactivarlo por I2C.
3. **Corriente de descarga.** Confirmar con los datasheets que el BATFET del BQ25601 y el umbral de
   sobrecorriente del DW01A con el FS8205A aguantan los picos de NEO hablando (unos 0,8 A a 5 V medidos en la
   protoboard, más a la tensión de la batería).
4. **Volumen del altavoz.** A la tensión de la batería el MAX98357A da menos potencia que a 5 V. Calcularlo
   con el datasheet y, si hace falta, subir la ganancia.
5. **Tamaño y disposición.** El pack va fuera del PCB, así que el área la fijan el módulo ESP32-S3
   (25,5 × 18 mm) y el módulo OLED. La OLED no puede tapar la antena del módulo, y el agujero del micrófono
   tiene que coincidir con la caja.
6. **Seguridad.** Las tres celdas deben ser del mismo modelo y estar a la misma tensión antes de unirlas.
   El montaje y las pruebas con baterías los hace Migue.

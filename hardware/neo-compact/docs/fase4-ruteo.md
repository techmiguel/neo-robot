# Placa compacta de NEO — Fase 4: ruteo y DRC

La placa queda ruteada en **4 capas** y el DRC no tiene errores de cobre. Las medidas del módulo
OLED siguen siendo las supuestas en la fase 3 (fila de pines a 1,5 mm del borde, taladros a 2,5 mm
y hueco de 1,5 mm bajo el módulo), porque Migue aún no las ha medido.

| Resultado | Valor |
|---|---|
| Capas | F.Cu y B.Cu de señal y GND, **In1.Cu plano de GND entero**, In2.Cu de señal |
| DRC (`--schematic-parity`) | **0 conexiones sin rutear, 0 errores de separación, cortocircuitos o taladros, 0 diferencias con el esquemático.** Quedan avisos de serigrafía (`silk_over_copper` 58, `silk_overlap` 36, `silk_edge_clearance` 8; la fase 5 los deja en 4) y `lib_footprint_mismatch` en U4 (vías térmicas agrandadas a propósito, como en NEO Lite) |
| Pistas | 573 tramos, 982 mm: 377 mm en F.Cu, 374 mm en In2.Cu y 231 mm en B.Cu (pasada con el par USB a mano) |
| Vías | 193: 169 de 0,6/0,3 mm, 6 de 0,7/0,35 mm y 18 de 0,8/0,4 mm. 106 son de GND: 70 de cosido y 9 térmicas en el pad de U1 |
| Esquemático | Regenerado con el nuevo mapa de GPIO (§ 2): ERC 0/0 y `verify_schematic.py` OK |
| Imágenes | `docs/img/fase4_render_top.png` y `docs/img/fase4_render_bottom.png` (ruteo de la fase 4; las del ruteo actual, en `fase5-acabado.md`) |

## Regeneración

Freerouting 2.6.0 necesita Java 25. Se indican con `FREEROUTING_JAR` y `FREEROUTING_JAVA`, y el PCB
se rutea con el Python de KiCad (`kicad-cli` en el PATH):

```
"C:/Program Files/KiCad/10.0/bin/python.exe" tools/build_pcb.py                  # colocación y plano In1
"C:/Program Files/KiCad/10.0/bin/python.exe" tools/route_pcb.py --stage route    # Freerouting y limpieza
"C:/Program Files/KiCad/10.0/bin/python.exe" tools/route_pcb.py --stage widen    # ensancha la potencia
"C:/Program Files/KiCad/10.0/bin/python.exe" tools/route_pcb.py --stage planes   # GND exterior y cosido
kicad-cli pcb drc --schematic-parity --severity-all kicad/NEO_Compact.kicad_pcb
```

Una pasada completa tarda unos 7 minutos. Con la misma colocación, Freerouting no da siempre el
mismo resultado. Por eso `route` comprueba con el DRC de KiCad que ninguna señal quede sin rutear
y se para si alguna queda. En ese caso se repiten `build_pcb.py` y `route`: en la fase 5, una de
cada dos o tres pasadas dejó una señal sin rutear.

## 1. Método

1. `build_pcb.py` coloca las piezas, pone 9 vías térmicas de 0,3/0,6 mm en el pad de U1 (3 × 3 con
   paso de 0,9 mm) y rellena el plano de GND de In1.Cu. Antes coloca el par USB ruteado a mano
   (`preroute_usb.py`, con el mecanismo de `preroute.py` de NEO Lite): pistas y vías bloqueadas, que
   Freerouting recibe como fijas y rodea. D+ y D− llevan 2 vías cada uno, las mismas capas (F.Cu e
   In2.Cu, junto al plano de GND) y la misma longitud, igualada con un meandro en D+ cuya profundidad
   se calcula con las posiciones reales de los pads.
2. `route_pcb.py --stage route` exporta el DSN con franjas de exclusión de 0,3 mm en el borde (en
   F.Cu, In2.Cu y B.Cu) y sin pistas ni vías en F.Cu bajo el cuerpo del módulo. Freerouting recibe
   In1.Cu como plano y lleva cada pad de GND a él con una vía. Después del SES:
   - quita los tramos duplicados o colgantes (función de NEO Lite), pero deshace la limpieza si deja
     alguna señal sin conectar;
   - corrige las vías en las que Freerouting mezcla el diámetro de una y el taladro de otra (anillo
     de 0,1 mm);
   - aparta las vías que incumplen la distancia entre taladros de JLCPCB (0,5 mm entre bordes), una
     regla que Freerouting no conoce. Las desplaza en pasos de 0,05 mm y arrastra sus pistas.
3. `--stage widen` ensancha las pistas de potencia (a 0,8 mm) y +3V3 (a 0,6 mm) donde caben con
   0,15 mm de separación. Se rutean a 0,4 mm porque llegan a pines de 0,5 mm de paso.
4. `--stage planes` pone GND en F.Cu y B.Cu con conexión directa en los pads SMD de GND y en los
   pads expuestos (U1, U4, U5, U7). Cose los planos con vías cada 2,5 mm (función de NEO Lite) y
   descarta las que pisan pistas de In2.Cu. Añade una vía en cada isla de GND que no tenga ninguna.

## 2. Cambios respecto a la fase 3

| Cambio | Motivo |
|---|---|
| **4 capas** en lugar de 2 | Con 2 capas todas las señales quedaban ruteadas, pero las pistas partían los dos planos de GND en islas. El GND de U3 (buck-boost), U5, U6, U7, D1 y Q1 quedaba suelto (16 conexiones) y en muchas islas ya no cabía una vía. Con el plano interior, cada pad de GND tiene su vía y la referencia del buck-boost y del audio es continua |
| Audio e I2C a la fila superior del módulo (tabla) | La columna izquierda del módulo queda contra el borde de la placa. Desde ahí no había por dónde sacar las señales: quedaban 12 conexiones sin rutear, casi todas de esa columna. La fila superior mira a los componentes y, sin cámara, GPIO9–13 están libres |
| C7, R3, R4, C1 y R6, D2, R19, R5, 0,6 mm a la izquierda | Las dos columnas dejaban un solo carril junto a los 6 pines izquierdos de U1, y CHG_STAT quedaba sin rutear |
| Clases Power y Rail3V3 a 0,4 mm; GND a 0,3 mm | Freerouting usa una sola anchura por neta y esas netas llegan a pines de 0,5 mm de paso. Se ensanchan después (§ 3) |
| Freerouting 2.6.0 (Java 25) en vez de la 2.1.0 de NEO Lite | Con la 2.1.0 quedaban 13 conexiones sin rutear con la misma colocación |

Mapa de GPIO nuevo. Si se pide, su firmware usará estos pines. El firmware actual es para el
devkit, con sus propios pines.

| Señal | Pin del módulo | GPIO | Antes (fase 2) |
|---|---|---|---|
| MIC_WS | 21 | 13 | 1 |
| MIC_SCK | 20 | 12 | 3 |
| MIC_SD | 22 | 14 | 14 |
| SPK_BCLK | 23 | 21 | 21 |
| SPK_LRCK | 24 | 47 | 47 |
| SPK_DIN | 25 | 48 | 41 |
| AMP_SD | 19 | 11 | 40 |
| I2C_SDA | 18 | 10 | 2 |
| I2C_SCL | 17 | 9 | 42 |
| CHG_INT, GAUGE_ALRT | 4, 5 | 4, 5 | sin cambio |

GPIO3 deja de usarse: es pin de arranque (fuente de JTAG), así que mejor libre. GPIO45/46 y GPIO35–37
siguen libres.

## 3. Anchura de las pistas de potencia

Cada red de potencia arranca a 0,4 mm y el ensanchado la sube a 0,8 mm (0,6 mm en +3V3) donde
cabe. Freerouting estrecha la pista unos tramos al entrar en los pines finos:

| Neta | Tramos de menos de 0,4 mm | Longitud total | El más largo | Ancho mínimo |
|---|---|---|---|---|
| BB_L1 (U3 → L2) | 1 | 1,08 mm | 1,08 mm | 0,24 mm |
| BAT | 2 | 0,52 mm | 0,50 mm | 0,28 mm |
| SYS | 3 | 0,40 mm | 0,25 mm | 0,25 mm |
| BB_L2 | 1 | 0,32 mm | 0,32 mm | 0,30 mm |
| +3V3 | 1 | 0,05 mm | 0,05 mm | 0,24 mm |
| SPK_P | 1 | 0,05 mm | 0,05 mm | 0,25 mm |

VBUS, BATN, CHG_SW, FET_D y SPK_N no tienen ningún tramo por debajo de 0,4 mm. El de BB_L1 (1 mm a
0,24 mm en el lazo del buck-boost) es el único que no es un simple cuello de pin. Se revisa en la
fase 6 contra la corriente de pico del TPS63802; no se ha medido ni calculado aquí.

## 4. Pendiente

Para Migue: las tres medidas del módulo OLED de la fase 3 (fila de pines, taladros y hueco bajo el
módulo). Si cambian, se regeneran la colocación y el ruteo con los mismos comandos.

Para las fases siguientes:

1. **Coste.** Estimado en la fase 6: 130,58 USD sin el PCB, más el PCB de 4 capas sin cotizar.
2. Serigrafía y vistas 3D con todas las piezas (fase 5).
3. Revisión (fase 6): el tramo estrecho de BB_L1 y los lazos del cargador y del buck-boost. El par
   USB, que en el primer ruteo automático difería en 3,36 mm y en una vía, ahora va a mano (§ 1).
4. Siguen abiertas las de fases anteriores: huellas locales de U3 y U7 contra el dibujo del
   datasheet, el corte por sobrecorriente del DW01A con el FS8205A, el volumen del altavoz sin 5 V
   y el micrófono nuevo frente al modelo de wake word.

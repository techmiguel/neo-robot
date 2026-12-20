# Placa compacta de NEO — Fase 5: vistas 3D, serigrafía y kicad-verify

El diseño es demostrativo y no se fabrica por ahora (decisión de Migue, 19-12-2026). Esta fase no
genera Gerber, BOM ni archivo de posiciones. Deja la placa presentable en 3D, limpia la serigrafía y
la pasa por kicad-verify.

![Vista isométrica, cara superior](img/fase5_iso_top.png)

![Vista isométrica, cara inferior](img/fase5_iso_bottom.png)

Vistas planas: `img/fase5_render_top.png` y `img/fase5_render_bottom.png`.

## 1. Modelos 3D

Todas las piezas tienen modelo, también el módulo OLED. Algunas huellas no traen modelo instalado en
la biblioteca de KiCad. Para esas, `build_pcb.py` (diccionario `MODELS`) asigna un encapsulado
equivalente o un modelo propio de `tools/gen_models.py`. Los modelos son solo para las vistas:
no cambian ningún pad.

| Pieza | Modelo | De dónde |
|---|---|---|
| U3 TPS63802 (VSON-10, 3 × 2 mm) | WSON-10 de 2 × 3 mm | KiCad, mismo cuerpo |
| U5 MAX98357A (TQFN-16, 3 × 3 mm) | TQFN-16 con pad expuesto de 1,6 mm | KiCad, mismo cuerpo |
| U7 MAX17048 (TDFN-8, 2 × 2 mm) | DFN-8 de 2 × 2 mm | KiCad, mismo cuerpo |
| L1 TDK VLS4012HBX (4 × 4 × 1,2 mm) | Sunlord SWPA4012S | KiCad, mismas medidas |
| J1 USB-C, SW1/SW2 | Cajas con las medidas de la ficha | `gen_models.py` |
| Módulo OLED 0,96" | Placa de 27 × 27 mm sobre la tira de pines (2,5 mm) y vidrio de 26 × 15 mm | `gen_models.py`, medidas de Migue |

El módulo OLED es una huella solo de placa (`OLED1`): no tiene pads y queda fuera del esquemático, la
BOM y las posiciones. Dónde va la pantalla dentro del módulo es supuesto (centrada), como la fila de
pines.

## 2. Serigrafía

Las referencias no caben entre los pads en una placa tan densa. Pasan a la capa de fabricación
(F.Fab/B.Fab), que se ve en el editor pero no se imprime. En el DRC quedan 4 avisos de
`silk_edge_clearance`: son los contornos de J1 y U4, que tocan el borde a propósito (la boca del USB-C
y la antena del módulo sobresalen).

## 3. kicad-verify

Configuración en `kicad/verification/pcb/`, como en NEO Lite:

- `requirements.yaml`: 4 capas, 30 × 51 mm y los 9 GPIO del mapa de la fase 4;
- `pins.yaml`: pines del ESP32-S3, del MAX98357A y del USB-C copiados de sus fichas;
- `design_intent.md`: lo que el esquemático no cuenta.

Hay que crearla a mano porque `kicadverify init` encuentra la configuración general de la carpeta
superior y se para.

```
kicadverify verify hardware/neo-compact/kicad --gate dev
```

Resultado de la puerta `dev`: ver la tabla de abajo. Pasan las comprobaciones deterministas: ERC, DRC
sin errores, paridad, requisitos de capas, tamaño y GPIO, y pines de las fichas.

El único fallo fue `PCB-KEEPOUT-001`: tres vías de cosido de GND dentro del círculo de 5 mm de H1/H2,
donde apoya la arandela o la cabeza del tornillo. `route_pcb.py` ya no cose dentro de ese círculo
(`MOUNT_KEEP`).

Quedan avisos para la revisión de la fase 6 (no bloquean `dev`):

| Aviso | Qué dice | Nota |
|---|---|---|
| KH-PP-001 | U3 VIN y U5 VDD en SYS «sin camino DC a una fuente» | Heurística: SYS sale del cargador (U1), no de un regulador que reconozca |
| KH-PU-001 | Sin pull-up en STAT de U1, OD del DW01A y PG de U3 | STAT lleva LED; OD y PG, a revisar contra la ficha |
| KH-UC-002 | Sin TVS en VBUS | Igual que NEO Lite; a decidir en la fase 6 |
| KH-PM-002 | Piezas a menos de 1 mm del borde | Placa de 30 mm de ancho; solo importa si se fabrica (panelizado) |
| KH-FD-001, KH-SS-001, KH-TE-001, PCB-FOOT-001 | Fiduciales, MPN, puntos de prueba, huellas aprobadas | De fabricación; fuera de alcance mientras no se fabrique |

Las puertas `fab` y `release` no se pasan: piden revisión independiente, firmas y archivos de
fabricación, y la placa no se va a fabricar.

# Placa compacta de NEO — Fase 6: paquete de fabricación y puerta `fab`

La placa no se pide por ahora: la prueba se hace con el devkit en placa perforada. Aun así se diseña
como si fuera a fabricarse. Esta fase deja listos los archivos para JLCPCB, estima el coste y pasa la
puerta `fab` de kicad-verify.

| Resultado | Valor |
|---|---|
| Paquete | `production/NEO_Compact_gerber.zip`: 4 capas de cobre, máscaras, pasta, serigrafía, contorno y taladros PTH/NPTH. También `NEO_Compact_BOM_JLC.csv` (31 grupos, 53 piezas, igual que la fase 1) y `NEO_Compact_CPL_JLC.csv` (53 piezas, todas en la cara superior) |
| Coste estimado (5 placas, PCBA económico) | **130,58 USD sin el PCB** (piezas y montaje de la fase 3: 134,58 menos los 4,00 del PCB de 2 capas), **más el PCB de 4 capas, sin cotizar**. JLCPCB no publica ese precio fuera de su cotizador |
| Montaje económico con 4 capas | Sí: la página de capacidades de PCBA de JLCPCB admite 2, 4 y 6 capas en el montaje económico (consultada el 20-12-2026) |
| Puerta `fab` | **BLOQUEADA por 7 requisitos**: 1 FAILED (par USB) y 6 NOT_VERIFIABLE que piden un dato o una revisión a mano (§ 2). 38 de 55 VERIFIED, 10 NOT_RUN (revisor independiente y firmas) |
| Archivos de fabricación frente al PCB | Gerber, taladros, BOM y CPL VERIFIED (FAB-GERBER, FAB-STALE, FAB-DRILL, FAB-BOM, FAB-CPL), con kicad-verify corregido (§ 3) |

Comandos (desde `hardware/neo-compact/`):

```
python tools/fab_outputs.py           # production/ y docs/data/jlc_rotaciones.csv
kicadverify verify kicad --gate fab
```

## 1. Paquete

`tools/fab_outputs.py` reutiliza el script de NEO Lite (`hardware/neo-lite/tools/fab_outputs.py`), que
ahora acepta el nombre de la placa, sus capas y sus bibliotecas locales. Las opciones son las mismas:
Gerber sin X2 (como pide la guía de KiCad de JLCPCB), serigrafía recortada por la máscara y taladros
Excellon en mm. La BOM se compara con la de la fase 1, y la BOM y el CPL deben tener las mismas
referencias. J2, J3 y J4 se sueldan a mano y quedan fuera de los dos.

Para la vista previa de JLCPCB, `docs/data/jlc_rotaciones.csv` lista 13 de 31 grupos a revisar antes
de confirmar un pedido:

- D1, D2, Q1, SW1/SW2, U1 y U2: girados respecto a la huella de EasyEDA.
- U4: el pad de GND está dividido de otra forma.
- L1, U3, U5, U6 y U7: el servicio de EasyEDA no devolvió una huella comparable.

El perfil de fabricación es el de 1-2 capas de JLCPCB con los mínimos de multicapa de su página de
capacidades: pista y separación de 0,09 mm, vía de 0,15/0,25 mm. Está marcado `confirmed: false`
hasta que alguien lo compruebe al pedir. El diseño usa 0,15 mm y vías de 0,3/0,6 mm, con margen.

## 2. Lo que bloquea la puerta

| Requisito | Estado | Qué es | Acción propuesta (decide Migue) |
|---|---|---|---|
| PCB-USB-001 | FAILED | D+ y D− difieren en 3,36 mm de longitud (límite por defecto 1,5 mm), y D+ lleva 3 vías frente a 2 de D−. Viene del ruteo automático | Rutear el par a mano, igualado y sin vías, o dispensarlo: a 12 Mbit/s (USB full speed), 3,4 mm son unos 20 ps sobre un bit de 83 ns |
| PCB-FOOT-001 | NOT_VERIFIABLE | 6 huellas que no son de la biblioteca de KiCad, sin aprobar: L1, U3 y U7 (locales), el USB-C, los pulsadores y el módulo OLED | Comprobarlas contra su ficha y añadirlas a `approved_footprints.txt` |
| PCB-WIDTH-001 | NOT_VERIFIABLE | +3V3 comprobada con 0,5 A. GND queda sin comprobar: tiene cuellos de 0,225 mm en los pines de U3 y U5, pero la corriente va por los planos | Revisar y dispensar los cuellos de GND |
| PCB-SILK-001 | NOT_VERIFIABLE | 198 de 199 elementos comprobados. El pad 3 de U6 (micrófono) tiene una forma que la herramienta no lee | Mirarlo en el editor y dispensarlo |
| CIR-POL-001 | NOT_VERIFIABLE | D1 (USBLC6, sin pines A/K) y D2 (LED, tensión de STAT sin declarar) | Comprobar el pin 1 de D1 en la vista previa y la orientación de D2; firmar HUM-POL-001 |
| ISO-SEP-001 | NOT_VERIFIABLE | Sin barreras de aislamiento declaradas | Desactivar: USB de 5 V y una celda de litio, sin red eléctrica |
| PCB-HOLE-001 | NOT_VERIFIABLE | Sin posiciones impuestas para H1/H2 | Desactivar hasta que haya caja, o dar las posiciones |

Las dispensas y desactivaciones llevan el nombre de quien las acepta: quedan para Migue.

Quedan como avisos, que no bloquean:

- sin TVS en VBUS (KH-UC-002);
- pull-ups de STAT, OD y PG (KH-PU-001);
- SYS sin reconocer como fuente (KH-PP-001);
- piezas cerca del borde (KH-PM-002);
- sin fiduciales (KH-FD-001);
- cobertura de MPN de la BOM (KH-SS-001; las piezas llevan su código LCSC);
- puntos de prueba (KH-TE-001);
- el tramo estrecho de BB_L1 (`fase4-ruteo.md`, § 3).

## 3. Dos falsos positivos de kicad-verify

Con la versión 0.8.0, dos requisitos bloqueaban por errores de la herramienta, no de la placa:

1. **FAB-GERBER-001 y FAB-STALE-001.** KiCad, sin X2, escribe la función de cada capa como
   comentario (`G04 #@! TF.FileFunction,…`), y kicad-verify solo leía la forma X2. Es el mismo fallo
   que bloqueaba NEO Lite (`../neo-lite/docs/fase6b-puerta-fab.md`).
2. **PCB-DRILL-001.** Comparaba el lado largo de un taladro ovalado con el lado corto del pad. Por eso
   marcaba sin anillo los anclajes del USB-C (ranura de 0,6 × 1,7 mm en un pad de 1,0 × 2,1 mm, con
   0,2 mm de anillo).

Los dos están corregidos en kicad-verify, con un test cada uno. Los resultados de esta tabla son con
esa corrección; la versión publicada (0.8.0) aún da los falsos positivos.

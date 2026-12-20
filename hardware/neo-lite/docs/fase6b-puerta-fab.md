# NEO Lite — Fase 6b: puerta `fab` de kicad-verify y coste del pedido (revisión C)

Verificación de la revisión C con kicad-verify antes de pedir la placa. El diseño no cambia en esta
fase: se añaden los requisitos (`kicad/verification/pcb/`), el workflow `hw-verify.yml` y el coste con
precios del 18-12-2026.

| Resultado | Valor |
|---|---|
| Veredicto de la puerta `fab` | **BLOQUEADA por 8 requisitos**: 3 FAILED y 5 NOT_VERIFIABLE (§ 2). Ninguno es un error de conexión |
| Requisitos | 48 aplicables: 30 VERIFIED, 3 FAILED, 5 NOT_VERIFIABLE, 10 NOT_RUN (revisor independiente y firmas humanas) |
| ERC, DRC, paridad esquemático/PCB, mapa de pines | Sin errores. DRC: los mismos avisos aceptados de la fase 6 |
| Pines críticos del datasheet (`pins.yaml`: U2, U4, J1) | VERIFIED |
| GPIO de U2 frente al firmware `neo_lite` (9 requisitos `PRJ-FW-*`) | VERIFIED |
| `review_pcb.py` (KiCad 10) | **24 de 24 comprobaciones OK** |
| Coste (5 placas, PCBA económico) | **81,94 USD** sin envío ni impuestos (16,39 por placa), precios y stock del 18-12-2026. Revisión C en octubre: 80,08 |
| Stock | Las 18 referencias en stock; la más justa, C1 (tántalo C444805): 1083 uds. |

Comandos (desde `hardware/neo-lite/`):

```
kicadverify verify kicad --gate fab
python tools/review_pcb.py            # con KICAD10_FOOTPRINT_DIR apuntando a las huellas de KiCad
python tools/bom_fase1.py             # consulta JLCPCB solo los códigos que no están en la caché
```

## 1. Qué se añadió

- `kicad/verification/pcb/requirements.yaml`: perfil `jlcpcb-1-2-layer-standard` y 9 requisitos que
  atan cada GPIO de U2 a la constante del firmware que lo usa (micrófono, I2S de salida, SD_MODE, I2C).
  Si alguien mueve un pin en el PCB o en el firmware, la puerta falla.
- `pins.yaml`: pines de alimentación, EN, USB y BOOT de U2; VDD/GND de U4; VBUS, GND, CC y D± de J1,
  copiados de los datasheets.
- `design_intent.md`: lo que el esquemático no dice (alimentación, conectores, decisiones a propósito).
- `.github/workflows/hw-verify.yml`: la puerta `fab` en CI solo cuando cambia `hardware/neo-lite/`. En push y PR
  solo informa (resumen del job y artefacto) mientras siga bloqueada, para no dejar `main` en rojo; para que
  bloquee, lanzarlo a mano (Actions → hw-verify → Run workflow).
- Las herramientas leen las librerías de KiCad de `KICAD10_FOOTPRINT_DIR`/`KICAD9_FOOTPRINT_DIR` (o
  `..._SYMBOL_DIR`) y, si no existen, de `/usr/share/kicad/` como antes. Así funcionan en Windows.

`production/` no se regeneró: se generó con KiCad 9.0.9 y el PCB no ha cambiado.

## 2. Lo que bloquea la puerta

| Requisito | Estado | Qué es | Acción propuesta |
|---|---|---|---|
| FAB-GERBER-001 | FAILED | «Faltan 10 capas obligatorias». **Falso positivo de kicad-verify**: los Gerber llevan la función de cada capa como comentario X1 (`G04 #@! TF.FileFunction,…`, lo que KiCad escribe sin X2) y kicad-verify solo lee la forma X2 (`%TF.FileFunction…%`). Las 9 capas y los taladros están en `production/gerber/` y en el zip | Corregir kicad-verify para que lea también la forma `G04 #@!` |
| FAB-STALE-001 | NOT_VERIFIABLE | Comparación Gerber/PCB: no se puede hacer por la misma causa | Se resuelve con lo anterior |
| FAB-CPL-001 | FAILED | Posición del CPL a 1,50 mm (J1) y 3,62 mm (U2) del centro de sus pads. El CPL usa el origen de la huella de KiCad, como pide la guía de JLCPCB; en estas dos huellas el origen no está en el centro de los pads | Comprobar J1 y U2 en la vista previa de JLCPCB (ya estaba en fase 5 § 4.2) y entonces firmar HUM-CPL-001 y dispensar los dos hallazgos |
| PCB-KEEPOUT-001 | FAILED | Pistas de la cara superior dentro del círculo de 5 mm de la arandela de H1 (/EN, /USB_DP, /USB_DN) y H2 (/BOOT y una vía de GND). Con máscara encima no hay contacto eléctrico, pero una arandela metálica puede rayar la máscara | Montar con separadores y arandelas de nailon y dispensarlo, o mover las pistas (cambia el ruteo y el par USB) |
| PCB-FOOT-001 | NOT_VERIFIABLE | 16 huellas sin aprobar contra su datasheet | Revisión manual; las aprobadas van a `approved_footprints.txt` |
| CIR-POL-001 | NOT_VERIFIABLE | D1 (USBLC6-2SC6) no tiene pines A/K y la herramienta no puede comprobar su orientación | Comprobar el pin 1 en la vista previa y dispensar |
| ISO-SEP-001 | NOT_VERIFIABLE | Sin barreras de aislamiento declaradas | Desactivar: solo 5 V de USB, sin red eléctrica |
| PCB-HOLE-001 | NOT_VERIFIABLE | Sin posiciones esperadas de los taladros de montaje | Desactivar hasta que haya caja, o dar las posiciones de H1/H2 |

Pendiente aparte de la puerta `fab`: el revisor independiente (`kicadverify review`, requisitos MOD-*)
y las firmas HUM-FIT, HUM-POL, HUM-CPL y HUM-PROTO, que son de Migue.

## 3. Avisos (no bloquean)

| Aviso | Lectura |
|---|---|
| KH-UC-002 «sin ESD en VBUS» | Falso positivo: el pin 5 de D1 (USBLC6-2SC6) es VBUS y protege esa línea |
| KH-UC-001 «sin condensador en VBUS» | Por diseño: C1 (47 µF de tántalo) está en +5V, después de F1, por el enchufado en caliente (fase 6 § 2.1) |
| KH-VM-001 cruce 5 V/3,3 V en SD_MODE, BCLK, LRCLK, DIN | Heurístico: el MAX98357A va a 5 V, pero sus entradas digitales aceptan niveles de 3,3 V (VIH 1,3 V) |
| KH-FD-001 sin fiduciales | El PCBA económico de JLCPCB no los exige |
| KH-PM-002 piezas junto al borde, U2 sobresale 21 mm | Por diseño: la antena del módulo sobresale del borde |
| KH-SS-001 / KH-DS-002 cobertura de MPN y datasheets | Las piezas pasivas solo llevan código LCSC; no afecta al pedido en JLCPCB |
| KH-TE-001 sin puntos de prueba en las redes | Hay TP1–TP3 (+5V, +3V3, GND) como pads |
| PCB-DRC-001, PCB-HYGIENE-001 | Los mismos avisos aceptados en la fase 6 |

## 4. Lista previa al pedido

La de `docs/fase5-fabricacion.md` sigue vigente. Con esta fase se añade:

1. Firmar en la vista previa de JLCPCB la posición de J1 y U2 y el pin 1 de D1 (FAB-CPL-001, CIR-POL-001).
2. Decidir la sujeción (nailon o mover pistas) para PCB-KEEPOUT-001.
3. Aprobar las 16 huellas (PCB-FOOT-001).
4. Volver a pasar `kicadverify verify kicad --gate fab` cuando kicad-verify lea los Gerber de KiCad.

## 5. Repetición con kicad-verify corregido (20-12-2026)

kicad-verify 0.8.0, con las dos correcciones de la tarea NE-KV: lee los Gerber sin X2 y compara los
taladros ovalados lado con lado (`../neo-compact/docs/fase6-fabricacion.md`, § 3). La placa y
`production/` no cambian.

| Resultado | Valor |
|---|---|
| Puerta `fab` | **BLOQUEADA por 6** (antes 8): 2 FAILED y 4 NOT_VERIFIABLE. 37 de 53 VERIFIED, 10 NOT_RUN |
| Resueltos | FAB-GERBER-001, FAB-STALE-001 y FAB-CPL-001 pasan a VERIFIED (los Gerber se leen; la comprobación del CPL de 0.8.0 ya no marca J1 ni U2) |
| Siguen | PCB-KEEPOUT-001 (las mismas 5 pistas y vía junto a H1/H2), PCB-FOOT-001 (2 huellas fuera de la biblioteca de KiCad), CIR-POL-001 (D1), ISO-SEP-001, PCB-HOLE-001 |
| Nuevo | **PCB-SILK-001 FAILED**: la comprobación nueva de 0.8.0 encuentra serigrafía sobre pads en D1 (pines 1, 3, 4 y 6) y de U4 sobre R7.2. Los Gerber se exportan con la serigrafía recortada por la máscara, así que la tinta no llega a los pads del archivo enviado; en el PCB sí se solapan. Acción propuesta: recortar esas líneas en `silk_cleanup.py`, regenerar `production/` y repetir |

El punto 4 de la lista previa al pedido queda hecho, y el paso 1 ya no necesita J1 ni U2.

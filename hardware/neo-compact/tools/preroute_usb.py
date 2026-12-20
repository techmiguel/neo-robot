#!/usr/bin/env python3
"""
preroute_usb.py — Par USB de la placa compacta, ruteado a mano y bloqueado antes de Freerouting.

build_pcb.py llama a usb(board) después de colocar las huellas. Pistas y vías quedan bloqueadas:
KiCad las exporta al DSN como fijas y Freerouting rutea el resto alrededor (como preroute.py de
NEO Lite, que hace el trabajo).

Las dos líneas llevan 2 vías cada una, usan las mismas capas (F.Cu e In2.Cu, junto al plano de GND
de In1.Cu) y tienen la misma longitud. Así pasan PCB-USB-001 de kicad-verify.

- En el USB-C los pads de D+ y D- se intercalan (B6, A7, A6, B7). D+ une B6 y A6 por la izquierda de
  la fila y baja a In2.Cu con una vía. D- une A7 y B7 por la derecha y sigue en F.Cu.
- D- sube por el pasillo entre los dos anclajes del blindaje hasta la fila inferior de D1 (pines 3-4,
  en flujo continuo). Desde el pin 3 baja a In2.Cu, rodea por arriba y llega a R13.
- D+ va por In2.Cu hasta una vía junto al pin 1 de D1 y sigue en F.Cu: fila superior de D1 (pines 1-6)
  y, por encima de R1/R2, hasta R12.
- La vía de GND (pin 2) y la de VBUS (pin 5) de D1 quedan entre las dos líneas y a la derecha.
- Un meandro en D+ (In2.Cu) iguala las longitudes; su profundidad se calcula con las posiciones reales
  de los pads.
"""
import importlib.util
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "preroute_lite", os.path.join(HERE, "..", "..", "neo-lite", "tools", "preroute.py"))
pr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pr)

W = 0.2          # 90 Ω diferencial no es posible en 1,6 mm con 0,15 mm de separación; a 12 Mbit/s basta
BUMP_Y = (131.6, 130.4)      # tramo de D+ en In2.Cu donde va el meandro (hacia la izquierda)
BUMP_MAX = 2.0


def tracks(bump):
    x0 = 120.95
    dp_in2 = [(x0, 132.75), (x0, BUMP_Y[0])]
    if bump > 0.01:
        dp_in2 += [(x0 - bump, BUMP_Y[0]), (x0 - bump, BUMP_Y[1]), (x0, BUMP_Y[1])]
    dp_in2 += [(x0, 124.3), (121.6, 123.65), (122.95, 123.65)]
    return [
        # --- D+: puente por la izquierda de la fila del USB-C y vía a In2.Cu
        ("/USB_DP", W, [("J1", "B6"), (121.6, 132.25), (121.6, 132.75), (121.6, 133.25), ("J1", "A6")]),
        ("/USB_DP", W, [(121.6, 132.75), (x0, 132.75)]),
        ("/USB_DP", W, dp_in2, "In2"),
        # vuelve a F.Cu junto al pin 1: fila superior de D1 y, por encima de R2, hasta R12
        ("/USB_DP", W, [(122.95, 123.65), ("D1", "1"), ("D1", "6")]),
        ("/USB_DP", W, [(122.95, 123.65), (119.0, 123.65), (119.0, 128.5), (118.09, 128.5), ("R12", "1")]),
        # --- D-: puente por la derecha, pasillo entre los anclajes y fila inferior de D1
        ("/USB_DN", W, [("J1", "A7"), (123.6, 132.75), (123.6, 133.75), ("J1", "B7")]),
        ("/USB_DN", W, [(123.6, 132.75), (125.0, 131.35), (125.0, 125.55)]),
        ("/USB_DN", W, [("D1", "3"), (125.0, 125.55), ("D1", "4")]),
        # baja a In2.Cu bajo el pin 3 y rodea por encima de la vía de D+ hasta R13
        ("/USB_DN", W, [("D1", "3"), (124.16, 126.5)]),
        ("/USB_DN", W, [(124.16, 126.5), (123.7, 126.04), (123.7, 123.25), (123.25, 122.8), (116.2, 122.8),
                        (115.49, 123.51), (115.49, 128.6)], "In2"),
        ("/USB_DN", W, [(115.49, 128.6), ("R13", "1")]),
        # --- GND y VBUS de D1
        ("GND", 0.3, [("D1", "2"), (122.95, 124.6)]),
        ("VBUS", 0.4, [("D1", "5"), (128.6, 124.6)]),
    ]


VIAS = [
    ("/USB_DP", 120.95, 132.75, 0.6, 0.3),
    ("/USB_DP", 122.95, 123.65, 0.6, 0.3),
    ("/USB_DN", 124.16, 126.5, 0.6, 0.3),
    ("/USB_DN", 115.49, 128.6, 0.6, 0.3),
    ("GND", 122.95, 124.6, 0.6, 0.3),
    ("VBUS", 128.6, 124.6, 0.7, 0.35),
]


def _length(board, net, tr):
    """Longitud de las pistas de `net` en la lista, con los pads en su posición real (mm)."""
    total = 0.0
    for n, _w, pts, *_ in tr:
        if n != net:
            continue
        xy = []
        for p in pts:
            if isinstance(p[0], str):
                pad = pr._pad(board, p[0], p[1])
                xy.append((pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6))
            else:
                xy.append(p)
        total += sum(math.dist(a, b) for a, b in zip(xy, xy[1:]))
    return total


def usb(board):
    skew = _length(board, "/USB_DN", tracks(0)) - _length(board, "/USB_DP", tracks(0))
    bump = skew / 2
    if not 0 <= bump <= BUMP_MAX:
        raise SystemExit(f"preroute_usb: D- {skew:+.2f} mm sobre D+, fuera de lo que iguala el meandro")
    pr.TRACKS, pr.VIAS = tracks(bump), VIAS
    n = pr.preroute(board)
    dp, dn = (_length(board, net, pr.TRACKS) for net in ("/USB_DP", "/USB_DN"))
    assert abs(dp - dn) < 0.05, (dp, dn)       # autocomprobación del meandro
    return n, dp, dn

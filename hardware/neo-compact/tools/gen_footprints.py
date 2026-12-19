#!/usr/bin/env python3
"""
gen_footprints.py — Huellas que no están en las bibliotecas de KiCad, generadas con los pads que
LCSC/JLCPCB asocian a la misma pieza (API de EasyEDA, vía ../neo-lite/tools/easyeda_pads.py).

  python3 gen_footprints.py        (escribe ../kicad/lib/NEO_Compact.pretty; necesita red)

Solo pads, contorno de fabricación, patio (courtyard) y marca del pin 1. Se revisan contra el
dibujo del datasheet en la fase 3 (colocación).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "neo-lite", "tools"))
from easyeda_pads import pads  # noqa: E402

OUT = os.path.join(HERE, "..", "kicad", "lib", "NEO_Compact.pretty")

# nombre de la huella, código LCSC, número de pads esperado, tamaño del cuerpo (mm), descripción
FOOTPRINTS = [
    ("Texas_DLA0010A_VSON-10_3x2mm_P0.5mm", "C2845237", 10, (2.0, 3.0),
     "TPS63802DLA, VSON-10 3 × 2 mm, pads de LCSC C2845237"),
    ("Maxim_TDFN-8-1EP_2x2mm_P0.5mm_EP1.2x0.8mm", "C2682616", 9, (2.0, 2.0),
     "MAX17048G+T10, TDFN-8 2 × 2 mm con pad expuesto, pads de LCSC C2682616"),
    ("L_Sunltech_SLO0415", "C325988", 2, (4.4, 4.2),
     "Inductor Sunltech SLO0415S1R0MTT 4,4 × 4,2 mm, pads de LCSC C325988"),
]


def mod(name, desc, pad_list, body):
    xs = [p["x"] - p["w"] / 2 for p in pad_list] + [p["x"] + p["w"] / 2 for p in pad_list] + [-body[0] / 2, body[0] / 2]
    ys = [p["y"] - p["h"] / 2 for p in pad_list] + [p["y"] + p["h"] / 2 for p in pad_list] + [-body[1] / 2, body[1] / 2]
    cx1, cx2 = round(min(xs) - 0.25, 2), round(max(xs) + 0.25, 2)
    cy1, cy2 = round(min(ys) - 0.25, 2), round(max(ys) + 0.25, 2)
    bx, by = body[0] / 2, body[1] / 2
    p1 = next(p for p in pad_list if p["num"] == "1")
    s = (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "neo_compact_gen_footprints")\n'
         f'\t(layer "F.Cu")\n\t(descr "{desc}")\n'
         f'\t(property "Reference" "REF**" (at 0 {cy1 - 1:.2f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
         f'\t(property "Value" "{name}" (at 0 {cy2 + 1:.2f} 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
         '\t(attr smd)\n'
         f'\t(fp_rect (start {-bx:.3f} {-by:.3f}) (end {bx:.3f} {by:.3f}) (stroke (width 0.1) (type default)) (fill no) (layer "F.Fab"))\n'
         f'\t(fp_rect (start {cx1:.2f} {cy1:.2f}) (end {cx2:.2f} {cy2:.2f}) (stroke (width 0.05) (type default)) (fill no) (layer "F.CrtYd"))\n')
    if len(pad_list) > 2:  # marca del pin 1 fuera del pad, hacia el exterior del cuerpo
        mx = p1["x"] - p1["w"] / 2 - 0.3 if p1["x"] < 0 else p1["x"]
        my = p1["y"] if p1["x"] < 0 else p1["y"] + (p1["h"] / 2 + 0.3) * (1 if p1["y"] > 0 else -1)
        s += f'\t(fp_circle (center {mx:.3f} {my:.3f}) (end {mx + 0.1:.3f} {my:.3f}) (stroke (width 0.2) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    for p in pad_list:
        if p["drill"]:
            raise SystemExit(f"{name}: pad {p['num']} pasante, no esperado")
        s += (f'\t(pad "{p["num"]}" smd rect (at {p["x"]:.3f} {p["y"]:.3f}) (size {p["w"]:.3f} {p["h"]:.3f}) '
              '(layers "F.Cu" "F.Paste" "F.Mask"))\n')
    return s + ")\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, code, n, body, desc in FOOTPRINTS:
        title, ps = pads(code)
        nums = sorted(p["num"] for p in ps)
        if len(ps) != n or len(set(nums)) != n:
            raise SystemExit(f"{name}: {len(ps)} pads ({nums}), se esperaban {n} distintos")
        open(os.path.join(OUT, f"{name}.kicad_mod"), "w", encoding="utf-8").write(mod(name, desc, ps, body))
        print(f"{name}: {n} pads ({title})")


if __name__ == "__main__":
    main()

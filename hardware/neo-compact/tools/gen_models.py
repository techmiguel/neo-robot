#!/usr/bin/env python3
"""
gen_models.py — Modelos 3D sencillos (VRML, cajas) de las piezas sin modelo en la biblioteca de KiCad
(fase 5). Escribe kicad/lib/NEO_Compact.3dshapes/*.wrl. Solo para las vistas 3D: las medidas son las
de la ficha de cada pieza, sin detalle de patas.

  - Módulo OLED 0,96" (27 × 27 mm, pantalla de 26 × 15 mm, medidas de Migue), encima de la placa
    sobre el plástico de 2,5 mm de la tira de pines. La posición de la pantalla en el módulo es supuesta
    (centrada), como la fila de pines.
  - Pulsador XKB TS-1187A (5,1 × 5,1 × 1,5 mm).
  - USB-C HRO TYPE-C-31-M-12 (8,94 × 7,3 × 3,16 mm, boca hacia el borde de la placa).

El origen de cada modelo es el de su huella y z = 0 es la cara de la placa. En VRML, KiCad cuenta
1 unidad = 0,1 pulgadas (2,54 mm).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "kicad", "lib", "NEO_Compact.3dshapes")
U = 2.54


def box(x1, y1, z1, x2, y2, z2, rgb):
    """Caja de (x1, y1, z1) a (x2, y2, z2) en mm, coordenadas de huella (y hacia abajo)."""
    cx, cy, cz = (x1 + x2) / 2 / U, -(y1 + y2) / 2 / U, (z1 + z2) / 2 / U
    sx, sy, sz = abs(x2 - x1) / U, abs(y2 - y1) / U, abs(z2 - z1) / U
    r, g, b = rgb
    return (f"Transform {{ translation {cx:.4f} {cy:.4f} {cz:.4f} children Shape {{\n"
            f"  appearance Appearance {{ material Material {{ diffuseColor {r} {g} {b} }} }}\n"
            f"  geometry Box {{ size {sx:.4f} {sy:.4f} {sz:.4f} }} }} }}\n")


def write(name, shapes):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="ascii", newline="\n") as f:
        f.write("#VRML V2.0 utf8\n" + "".join(shapes))


def main():
    # módulo OLED: placa de 27 × 27 × 1,2 mm a 2,5 mm de altura, vidrio de 26 × 15 × 1,4 mm encima
    write("OLED_0.96in_27x27mm.wrl", [
        box(-13.5, -13.5, 2.5, 13.5, 13.5, 3.7, (0.05, 0.25, 0.6)),
        box(-13.0, -7.5, 3.7, 13.0, 7.5, 5.1, (0.12, 0.12, 0.14)),
        box(-11.0, -5.5, 5.1, 11.0, 5.5, 5.12, (0.02, 0.02, 0.03)),     # zona activa
    ])
    write("SW_XKB_TS-1187A.wrl", [
        box(-2.55, -2.55, 0, 2.55, 2.55, 0.9, (0.75, 0.75, 0.78)),
        box(-1.25, -1.25, 0.9, 1.25, 1.25, 1.5, (0.1, 0.1, 0.1)),
    ])
    # USB-C: la huella de KiCad tiene la fila de pads en y = −4,04 y la boca hacia +y
    write("USB_C_HRO_TYPE-C-31-M-12.wrl", [
        box(-4.47, -3.4, 0, 4.47, 3.9, 3.16, (0.78, 0.78, 0.8)),
        box(-3.4, 3.85, 0.6, 3.4, 3.92, 2.56, (0.05, 0.05, 0.05)),       # boca
    ])
    print(f"modelos en {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()

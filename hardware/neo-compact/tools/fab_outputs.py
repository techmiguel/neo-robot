#!/usr/bin/env python3
"""
fab_outputs.py — Paquete de fabricación de la placa compacta para JLCPCB.

  python fab_outputs.py [--offline]

Usa fab_outputs.py de NEO Lite con las rutas de esta placa y sus 4 capas de cobre. Escribe en
production/ los Gerber y taladros (NEO_Compact_gerber.zip), la BOM y el CPL de JLCPCB, y en
docs/data/ la tabla de giros KiCad → EasyEDA. La BOM se compara con la de la fase 1 (tools/bom_fase1.py).
La placa no se fabrica por ahora: el paquete está listo por si se pide.
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
LITE = os.path.join(HERE, "..", "..", "neo-lite", "tools", "fab_outputs.py")

spec = importlib.util.spec_from_file_location("fab_lite", LITE)
fab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fab)
sys.path.insert(0, HERE)          # bom_fase1 de esta placa antes que la de NEO Lite

fab.NAME = "NEO_Compact"
fab.PCB = os.path.join(ROOT, "kicad", "NEO_Compact.kicad_pcb")
fab.SCH = os.path.join(ROOT, "kicad", "NEO_Compact.kicad_sch")
fab.OUT = os.path.join(ROOT, "production")
fab.DATA = os.path.join(ROOT, "docs", "data")
fab.LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"] + fab.LAYERS[2:]
fab.NOTES = {}
fab.LIBDIRS = {"NEO_Compact": os.path.join(ROOT, "kicad", "lib")}

if __name__ == "__main__":
    fab.main(*sys.argv[1:])

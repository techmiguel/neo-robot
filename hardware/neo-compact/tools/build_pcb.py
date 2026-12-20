#!/usr/bin/env python3
"""
build_pcb.py — Crea el PCB de la placa compacta desde la netlist del esquemático y coloca las
piezas (fase 3). Se ejecuta con el Python de KiCad (necesita pcbnew y sexpdata):

  "C:/Program Files/KiCad/10.0/bin/python.exe" tools/build_pcb.py

Reutiliza de NEO Lite (../neo-lite/tools/build_pcb.py) la lectura de la netlist, el contorno y las
reglas. Aquí cambian el tamaño, las clases de neta, la colocación (PLACE), la cara inferior para
los conectores de cable (J2, J3) y el dibujo del módulo OLED que va encima.

Disposición «apilada»: el módulo OLED (27 × 27 mm) va arriba, soldado por su tira de pines con un
separador de plástico; debajo de él, en la placa, solo piezas bajas (≤ 1,5 mm). El ESP32-S3 abajo
a la izquierda con la antena fuera del borde inferior; a su derecha, USB-C y pulsadores.
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "neo-lite", "tools"))
import build_pcb as lb  # noqa: E402
sys.path.insert(0, HERE)
import preroute_usb  # noqa: E402

KDIR = os.path.join(HERE, "..", "kicad")
LOCAL = os.path.join(KDIR, "lib")
PCB = os.path.join(KDIR, "NEO_Compact.kicad_pcb")
lb.SCH = os.path.join(KDIR, "NEO_Compact.kicad_sch")

# Contorno: 30 × 51 mm, esquinas de 1 mm
lb.X0, lb.Y0, lb.W, lb.H, lb.RC = 100.0, 100.0, 30.0, 51.0, 1.0

# Módulo OLED de Migue: 27 × 27 mm (pantalla de 26 × 15 mm), centrado arriba. Pendiente de medir en el módulo (fase 3, § 5):
OLED = {"x": 101.5, "y": 100.5, "size": 27.0,
        "pin_row": 1.5,          # de su borde superior a la fila de pines (típico; sin medir)
        "gap": 1.5}              # altura máxima de las piezas bajo el módulo (separador 2,5 mm − su cara trasera)
PIN1_X = OLED["x"] + OLED["size"] / 2 - 1.5 * 2.54   # 4 pines de 2,54 mm centrados en el módulo
PIN_Y = OLED["y"] + OLED["pin_row"]

# ref -> (x, y, rotación). Cara superior salvo BACK.
BACK = {"J2", "J3"}           # conectores THT de cable, soldados a mano por debajo
PLACE = {
    # --- ESP32-S3: girado 180°, la antena (6,3 mm) sobresale del borde inferior; el límite cuerpo/antena
    # (y = +6,75 mm girado) coincide con el borde, como en NEO Lite
    "U4": (110.0, 144.25, 180),
    # franja derecha del módulo: 3V3 (pin 2) y EN (pin 3) abajo; D-/D+ (13/14) arriba
    "C12": (121.0, 148.6, 90), "C13": (121.0, 145.6, 90), "R11": (121.0, 143.3, 90), "C17": (121.0, 141.1, 90),
    "R12": (118.6, 129.4, 0), "R13": (116.0, 129.4, 0),
    # --- columna derecha: USB-C hacia el borde derecho, pulsadores debajo
    "J1": (126.65, 133.0, 90), "SW2": (126.1, 141.4, 0), "SW1": (126.1, 147.3, 0),
    # franja entre la OLED y el módulo: puntos de prueba
    "TP1": (103.0, 129.6, 0), "TP2": (106.0, 129.6, 0), "TP3": (109.0, 129.6, 0),
    # --- bajo la OLED, a la derecha: entrada USB y cargador (flujo de abajo arriba)
    "D1": (125.3, 124.6, 0), "R1": (121.2, 125.6, 0), "R2": (121.2, 124.4, 0),
    "C1": (120.4, 122.4, 90),
    "U1": (124.3, 117.8, 0), "C2": (128.6, 118.0, 90), "C6": (128.6, 113.6, 90), "C7": (120.4, 116.0, 90),
    "R3": (120.4, 118.1, 90), "R4": (120.4, 120.2, 90), "R5": (118.4, 122.6, 90),
    "L1": (125.5, 109.0, 0), "C3": (125.5, 113.0, 0), "C4": (121.0, 109.0, 90), "C5": (118.9, 112.0, 90),
    "R6": (118.4, 115.0, 90), "D2": (118.4, 117.6, 90), "R19": (118.4, 120.4, 90),
    # --- bajo la OLED, en el centro: batería (J3 por debajo), protección y medidor
    "J3": (111.0, 107.3, 0),
    "U2": (112.0, 112.6, 0), "Q1": (112.0, 116.8, 0), "R7": (115.4, 111.6, 90), "C8": (115.4, 113.8, 90),
    "R8": (115.4, 116.6, 90),
    "U7": (112.2, 120.8, 0), "C19": (115.2, 120.0, 90), "C16": (115.2, 122.2, 90), "R16": (109.4, 121.0, 90),
    # 3V3: buck-boost junto a la franja que baja al pin 3V3
    "U3": (114.0, 125.4, 90), "L2": (110.6, 125.6, 90), "C9": (117.6, 125.6, 90),
    "C10": (107.4, 123.2, 0), "C11": (107.4, 125.0, 0), "R9": (112.0, 128.6, 0), "R10": (112.0, 129.9, 0),
    # --- bajo la OLED, a la izquierda: amplificador (J2 por debajo), micrófono y pull-ups de I2C
    "U5": (104.4, 120.0, 0), "C18": (101.9, 115.6, 90), "C14": (104.0, 116.6, 0),
    "R14": (107.4, 117.6, 90), "R15": (107.4, 120.4, 90),
    "J2": (102.8, 110.0, 0),
    "U6": (104.0, 125.6, 0), "C15": (101.6, 123.6, 90),
    "R17": (108.0, 104.6, 0), "R18": (108.0, 105.8, 0),
    # --- módulo OLED: tira de 4 pines (GND, VCC, SCL, SDA de izquierda a derecha) y taladros M2 en sus
    # esquinas superiores (a confirmar con los del módulo)
    "J4": (PIN1_X, PIN_Y, 90),
    "H1": (104.0, 103.0, 0), "H2": (126.0, 103.0, 0),
}

# Clases de neta (mm). Corrientes: carga 2,04 A (SW, SYS, BAT y la protección), picos de NEO al
# hablar y el inductor del buck-boost. Freerouting usa una sola anchura por neta y estas netas
# llegan a pines de 0,5 mm de paso (U1, U3): se rutean a 0,4 mm, lo más ancho que entra en esos
# pines con 0,15 mm de separación, y route_pcb.py las ensancha después a WIDE donde hay sitio.
lb.NETCLASSES = {
    "Default": {"track": 0.2, "clearance": 0.15, "via_d": 0.6, "via_drill": 0.3},
    "Power": {"track": 0.4, "clearance": 0.15, "via_d": 0.8, "via_drill": 0.4,
              "nets": ["VBUS", "/SYS", "/BAT", "/BATN", "/FET_D", "/CHG_SW", "/BB_L1", "/BB_L2"]},
    "Rail3V3": {"track": 0.4, "clearance": 0.15, "via_d": 0.7, "via_drill": 0.35, "nets": ["+3V3"]},
    "GND": {"track": 0.3, "clearance": 0.15, "via_d": 0.6, "via_drill": 0.3, "nets": ["GND"]},
    "Speaker": {"track": 0.4, "clearance": 0.15, "via_d": 0.7, "via_drill": 0.35, "nets": ["/SPK_P", "/SPK_N"]},
    "USB": {"track": 0.2, "clearance": 0.15, "via_d": 0.6, "via_drill": 0.3,
            "nets": ["/USB_DP", "/USB_DN", "/ESP_DP", "/ESP_DN"]},
}
WIDE = {"Power": 0.8, "Rail3V3": 0.6}   # anchura objetivo del ensanchado (route_pcb.py)
HAND = {"J2", "J3", "J4"}     # soldados a mano: fuera de la BOM y del archivo de posiciones de JLCPCB
# Modelos 3D de las piezas cuya huella no trae uno instalado (fase 5), solo para las vistas: ref ->
# (archivo, giro en z). KIC = biblioteca de KiCad (cuerpo igual, otro fabricante); LOC = gen_models.py
KIC, LOC = "${KICAD10_3DMODEL_DIR}", "${KIPRJMOD}/lib/NEO_Compact.3dshapes"
MODELS = {
    "U3": (f"{KIC}/Package_SON.3dshapes/WSON-10-1EP_2x3mm_P0.5mm_EP0.84x2.4mm.step", 0),
    "U5": (f"{KIC}/Package_DFN_QFN.3dshapes/TQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm.step", 0),
    "U7": (f"{KIC}/Package_DFN_QFN.3dshapes/DFN-8-1EP_2x2mm_P0.5mm_EP0.6x1.2mm.step", 90),
    "L1": (f"{KIC}/Inductor_SMD.3dshapes/L_Sunlord_SWPA4012S.step", 0),
    "J1": (f"{LOC}/USB_C_HRO_TYPE-C-31-M-12.wrl", 0),
    "SW1": (f"{LOC}/SW_XKB_TS-1187A.wrl", 0),
    "SW2": (f"{LOC}/SW_XKB_TS-1187A.wrl", 0),
}


def oled_drawing(board):
    """Contorno del módulo OLED en la capa de usuario, para colocar y para la caja."""
    x, y, s = OLED["x"], OLED["y"], OLED["size"]
    r = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_RECT)
    r.SetStart(lb.pt(x, y))
    r.SetEnd(lb.pt(x + s, y + s))
    r.SetLayer(pcbnew.Dwgs_User)
    r.SetWidth(lb.mm(0.15))
    board.Add(r)
    t = pcbnew.PCB_TEXT(board)
    t.SetText(f"MODULO OLED {s:.0f}x{s:.0f} (encima): piezas <= {OLED['gap']} mm debajo")
    t.SetPosition(lb.pt(x + s / 2, y + s - 1.5))
    t.SetLayer(pcbnew.Dwgs_User)
    t.SetTextSize(pcbnew.VECTOR2I(lb.mm(0.8), lb.mm(0.8)))
    board.Add(t)


def oled_model(board):
    """Huella solo de placa (sin pads, fuera del esquemático, la BOM y las posiciones) con el modelo
    3D del módulo OLED, centrada en él: así se ve en las vistas 3D."""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetReference("OLED1")
    fp.Reference().SetVisible(False)
    fp.SetValue("OLED 0.96in 27x27")
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = "${KIPRJMOD}/lib/NEO_Compact.3dshapes/OLED_0.96in_27x27mm.wrl"
    fp.Models().push_back(m)
    s = OLED["size"]
    fp.SetPosition(lb.pt(OLED["x"] + s / 2, OLED["y"] + s / 2))
    board.Add(fp)


def inner_gnd(board):
    """Plano de GND en In1.Cu sobre toda la placa (0,3 mm del borde), relleno antes de rutear:
    Freerouting lo recibe como plano y lleva cada pad de GND a él con una vía."""
    z = pcbnew.ZONE(board)
    z.SetLayer(pcbnew.In1_Cu)
    z.SetNet(board.FindNet("GND"))
    o = z.Outline()
    o.NewOutline()
    x1, y1, x2, y2 = lb.X0, lb.Y0, lb.X0 + lb.W, lb.Y0 + lb.H
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        o.Append(lb.mm(x), lb.mm(y))
    z.SetLocalClearance(lb.mm(0.2))
    z.SetMinThickness(lb.mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetZoneName("GND_In1.Cu")
    z.SetAssignedPriority(1)
    board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def thermal_vias(board):
    """Vías térmicas fijas en el pad expuesto de U1 (BQ25601), rejilla de 3 × 3 con paso de 0,9 mm,
    0,3/0,6 mm (sin suplemento en JLCPCB). Bloqueadas: Freerouting las trata como fijas."""
    u1 = board.FindFootprintByReference("U1")
    ep = next(p for p in u1.Pads() if p.GetNumber() == "25")
    c = ep.GetPosition()
    n = 0
    for dx in (-0.9, 0, 0.9):
        for dy in (-0.9, 0, 0.9):
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(c.x + lb.mm(dx), c.y + lb.mm(dy)))
            v.SetWidth(lb.mm(0.6))
            v.SetDrill(lb.mm(0.3))
            v.SetNet(ep.GetNet())
            v.SetLocked(True)
            board.Add(v)
            n += 1
    return n


def main():
    comps, pinnets = lb.read_netlist()
    missing, extra = set(comps) - set(PLACE), set(PLACE) - set(comps)
    if missing or extra:
        raise SystemExit(f"PLACE no coincide con la netlist: faltan {sorted(missing)}, sobran {sorted(extra)}")

    board = pcbnew.CreateEmptyBoard()
    lb.rules(board)
    # 4 capas: F.Cu y B.Cu de señal, In1.Cu plano de GND entero, In2.Cu de señal. Con 2 capas las
    # pistas partían los dos planos de GND en islas y el GND de U3, U5, U6 y U7 quedaba suelto
    board.GetDesignSettings().SetCopperLayerCount(4)
    board.SetCopperLayerCount(4)
    board.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    board.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_SIGNAL)
    lb.outline(board)
    oled_drawing(board)
    netinfo = {}
    for name in sorted(set(pinnets.values())):
        netinfo[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(netinfo[name])

    for ref in sorted(comps):
        c = comps[ref]
        lib, name = c["footprint"].split(":")
        fp = pcbnew.FootprintLoad(os.path.join(LOCAL if lib == "NEO_Compact" else lb.FPDIR, f"{lib}.pretty"), name)
        if fp is None:
            raise SystemExit(f"{ref}: no se pudo cargar {c['footprint']}")
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        for k in ("LCSC", "MPN"):
            v = c["fields"].get(k) or c["props"].get(k)
            if v:
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)   # KiCad 10: GetField; KiCad 9: GetFieldByName
        for k in ("Description", "Datasheet"):              # paridad con el esquemático
            if c["fields"].get(k) and c["fields"][k] != "~":
                fp.SetField(k, c["fields"][k])
                fp.GetField(k).SetVisible(False)
        if ref.startswith(("TP", "H")) or ref in HAND:
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        if ref in MODELS:
            m = pcbnew.FP_3DMODEL()
            m.m_Filename, rz = MODELS[ref]
            m.m_Rotation = pcbnew.VECTOR3D(0, 0, rz)
            fp.Models().clear()
            fp.Models().push_back(m)
        # referencias fuera de la serigrafía (no caben entre pads en una placa tan densa): quedan en la
        # capa de fabricación, que sí se ve en el editor
        fp.Reference().SetLayer(pcbnew.F_Fab)       # Flip() la pasa a B.Fab en J2 y J3
        if ref == "U4":   # vías térmicas de 0,2 mm a 0,3/0,6 mm, sin suplemento de JLCPCB (como NEO Lite)
            for pad in fp.Pads():
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and pad.GetDrillSize().x < lb.mm(0.3):
                    pad.SetDrillSize(pcbnew.VECTOR2I(lb.mm(0.3), lb.mm(0.3)))
                    pad.SetSize(pcbnew.VECTOR2I(lb.mm(0.6), lb.mm(0.6)))
        x, y, rot = PLACE[ref]
        fp.SetPosition(lb.pt(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        if ref in BACK:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        for pad in fp.Pads():
            net = pinnets.get((ref, pad.GetNumber()))
            if net is not None:
                pad.SetNet(netinfo[net])

    # el orden de la tira debe ser el del módulo visto de frente: GND, VCC, SCL, SDA de izquierda a derecha
    j4 = sorted((p for p in board.FindFootprintByReference("J4").Pads()), key=lambda p: p.GetPosition().x)
    order = [p.GetNetname() for p in j4]
    if order != ["GND", "+3V3", "/I2C_SCL", "/I2C_SDA"]:
        raise SystemExit(f"J4 en orden {order}: no coincide con el módulo OLED")

    oled_model(board)
    n_usb, dp, dn = preroute_usb.usb(board)          # par USB a mano, bloqueado (Freerouting lo respeta)
    n_vias = thermal_vias(board)
    inner_gnd(board)
    pcbnew.SaveBoard(PCB, board)
    # SaveBoard reescribe el .kicad_pro: se reponen los ajustes de ERC de gen_schematic.py
    pro_path = os.path.join(KDIR, "NEO_Compact.kicad_pro")
    pro = json.load(open(pro_path))
    pro.setdefault("erc", {}).setdefault("rule_severities", {}).update(
        {"lib_symbol_issues": "ignore", "lib_symbol_mismatch": "ignore", "footprint_link_issues": "ignore"})
    json.dump(pro, open(pro_path, "w"), indent=2)
    with open(os.path.join(KDIR, "fp-lib-table"), "w") as fh:
        fh.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "NEO_Compact") (type "KiCad") '
                 '(uri "${KIPRJMOD}/lib/NEO_Compact.pretty") (options "") '
                 '(descr "Huellas generadas de la placa compacta"))\n)\n')
    print(f"{PCB}: {len(comps)} huellas, {len(netinfo)} netas, contorno {lb.W:.0f} × {lb.H:.0f} mm, "
          f"{n_vias} vías térmicas en U1; par USB a mano ({n_usb} elementos, D+ {dp:.2f} mm, D- {dn:.2f} mm)")


if __name__ == "__main__":
    sys.exit(main())

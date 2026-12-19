#!/usr/bin/env python3
"""
verify_schematic.py — Comprueba el esquemático de la placa compacta contra su descripción y
contra las decisiones de la fase 1 (fase 2).

  python3 verify_schematic.py          (necesita kicad-cli en el PATH)

Reutiliza la lectura de netlist de NEO Lite (../neo-lite/tools/verify_schematic.py):
1. Cada pin está en la neta que pretende gen_schematic.py (docs/data/intent_schematic.json).
2. Ninguna neta con nombre queda con un solo pin.
3. Las huellas existen (bibliotecas de KiCad o kicad/lib/NEO_Compact.pretty).
4. Las piezas montables y sus LCSC coinciden con la BOM de la fase 1 (tools/bom_fase1.py).
5. Reglas eléctricas: ESP32-S3, USB-C, cargador, protección del pack, 3V3, audio, I2C.
Termina con código 1 si algo falla.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(HERE, "..", "..", "neo-lite", "tools"))
import verify_schematic as lv  # noqa: E402  (lee la netlist con kicad-cli)

lv.SCH = os.path.join(ROOT, "kicad", "NEO_Compact.kicad_sch")
_spec = importlib.util.spec_from_file_location("compact_bom", os.path.join(HERE, "bom_fase1.py"))
_bom = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bom)
BOM = _bom.lite.BOM
clean = lv.clean


def ohms(v):
    return float(v.replace("k", "")) * 1e3 if v.endswith("k") else float(v)


def main():
    errs = []
    intent = json.load(open(os.path.join(ROOT, "docs", "data", "intent_schematic.json"), encoding="utf-8"))
    comps, pin2net, nets = lv.read_netlist()

    # 1. pin a pin
    for who, want in sorted(intent["intent"].items()):
        got = pin2net.get(who)
        if want == "NC":
            if got is not None and not got.startswith("unconnected-"):
                errs.append(f"{who}: debía quedar sin conectar y está en {got}")
        elif got is None or clean(got) != want:
            errs.append(f"{who}: neta {got}, se esperaba {want}")
    # 2. netas de un solo pin
    for name, nodes in nets.items():
        if not name.startswith("unconnected-") and len(nodes) < 2:
            errs.append(f"neta {name} con un solo pin: {nodes}")
    # 3. huellas
    for ref, c in comps.items():
        fp = c["footprint"]
        if not fp:
            errs.append(f"{ref}: sin huella")
            continue
        libn, name = fp.split(":")
        base = os.path.join(ROOT, "kicad", "lib") if libn == "NEO_Compact" else lv.FPDIR
        if not os.path.exists(os.path.join(base, f"{libn}.pretty", f"{name}.kicad_mod")):
            errs.append(f"{ref}: huella {fp} no existe")
    # 4. BOM de la fase 1
    bom = {r: code for refs, _v, _f, code, _j, _n in BOM for r in refs.split(",")}
    parts = intent["parts"]
    mounted = {r for r, p in parts.items() if p["in_bom"] and not p["dnp"]}
    if mounted != set(bom):
        errs.append(f"piezas montadas distintas de la BOM: sobran {sorted(mounted - set(bom))}, "
                    f"faltan {sorted(set(bom) - mounted)}")
    for r in mounted & set(bom):
        if parts[r]["lcsc"] != bom[r]:
            errs.append(f"{r}: LCSC {parts[r]['lcsc']} en el esquemático, {bom[r]} en la BOM")

    # 5. reglas eléctricas
    def net(who):
        return clean(pin2net.get(who, "?"))

    def expect(who, want, why):
        if net(who) != want:
            errs.append(f"{who} ({why}): {net(who)}, se esperaba {want}")

    esp = {  # pin del módulo WROOM-1 -> neta (GPIO entre paréntesis)
        "39": "MIC_WS", "15": "MIC_SCK", "22": "MIC_SD",           # GPIO1, GPIO3, GPIO14 (como NEO)
        "23": "SPK_BCLK", "24": "SPK_LRCK", "34": "SPK_DIN",       # GPIO21, GPIO47, GPIO41 (como NEO)
        "33": "AMP_SD", "38": "I2C_SDA", "35": "I2C_SCL",          # GPIO40, GPIO2, GPIO42 (NEO Lite)
        "4": "CHG_INT", "5": "GAUGE_ALRT",                         # GPIO4, GPIO5
        "27": "BOOT", "13": "ESP_DN", "14": "ESP_DP", "3": "EN", "2": "+3V3", "1": "GND", "40": "GND", "41": "GND"}
    for pin, want in esp.items():
        expect(f"U4.{pin}", want, "mapa de pines del ESP32-S3")
    for pin, why in (("16", "GPIO46, pin de arranque"), ("26", "GPIO45, pin de arranque"),
                     ("28", "GPIO35, PSRAM octal"), ("29", "GPIO36, PSRAM octal"), ("30", "GPIO37, PSRAM octal")):
        if not pin2net.get(f"U4.{pin}", "unconnected-").startswith("unconnected-"):
            errs.append(f"U4.{pin} ({why}) debe quedar sin conectar")
    if {r for r, _ in nets.get("/BOOT", [])} != {"U4", "SW2"}:
        errs.append("GPIO0 (BOOT) solo debe ir a U4 y SW2")
    if comps["U4"]["footprint"] != "RF_Module:ESP32-S3-WROOM-1":
        errs.append(f"U4: huella {comps['U4']['footprint']}, se esperaba la del WROOM-1")
    if any(clean(n) in ("+5V", "5V") for n in nets):
        errs.append("no debe haber raíl de 5 V: NEO se alimenta de SYS (batería o USB)")

    rules = [
        # USB-C
        ("J1.A5", "CC1", "CC1"), ("J1.B5", "CC2", "CC2"), ("R1.1", "CC1", "5,1 kΩ en CC1"), ("R1.2", "GND", "CC1 a GND"),
        ("R2.1", "CC2", "5,1 kΩ en CC2"), ("R2.2", "GND", "CC2 a GND"), ("J1.A4", "VBUS", "VBUS del conector"),
        ("R12.1", "USB_DP", "22 Ω en D+"), ("R12.2", "ESP_DP", "D+ al GPIO20"),
        ("R13.1", "USB_DN", "22 Ω en D-"), ("R13.2", "ESP_DN", "D- al GPIO19"),
        ("D1.1", "USB_DP", "ESD en D+"), ("D1.3", "USB_DN", "ESD en D-"), ("D1.5", "VBUS", "ESD en VBUS"),
        # cargador BQ25601 (SLUSCK5A)
        ("U1.24", "VBUS", "VBUS del cargador"), ("U1.1", "VBUS", "VAC unido a VBUS (datasheet)"),
        ("U1.9", "GND", "CE bajo: carga habilitada"), ("U1.2", "CHG_PSEL", "PSEL"), ("R5.2", "GND", "PSEL bajo: 2,4 A"),
        ("U1.11", "CHG_TS", "TS"), ("R3.1", "REGN", "TS: 10 k desde REGN"), ("R4.2", "GND", "TS: 10 k a GND"),
        ("U1.15", "SYS", "SYS"), ("U1.16", "SYS", "SYS"), ("U1.13", "BAT", "BAT"), ("U1.14", "BAT", "BAT"),
        ("L1.1", "CHG_SW", "inductor del cargador en SW"), ("L1.2", "SYS", "inductor del cargador a SYS"),
        ("C6.1", "CHG_BTST", "bootstrap"), ("C6.2", "CHG_SW", "bootstrap a SW"),
        ("U1.6", "I2C_SDA", "I2C del cargador"), ("U1.5", "I2C_SCL", "I2C del cargador"), ("U1.25", "GND", "pad térmico"),
        # protección del pack: DW01A + FS8205A en el negativo
        ("J3.1", "BAT", "BAT+ del pack"), ("J3.2", "BATN", "BAT- del pack (negativo de las celdas)"),
        ("U2.6", "BATN", "GND del DW01A al negativo de las celdas"), ("U2.5", "DW_VCC", "VCC del DW01A"),
        ("R7.1", "BAT", "R7 desde BAT+"), ("C8.2", "BATN", "C8 al negativo de las celdas"),
        ("U2.1", "DW_OD", "OD"), ("Q1.6", "DW_OD", "G1 = OD: descarga"), ("U2.3", "DW_OC", "OC"),
        ("Q1.4", "DW_OC", "G2 = OC: carga"), ("Q1.1", "BATN", "S1 al negativo de las celdas"),
        ("Q1.3", "GND", "S2 a P- (GND de la placa)"), ("Q1.2", "FET_D", "drenador común"), ("Q1.5", "FET_D", "drenador común"),
        ("U2.2", "DW_CS", "CS"), ("R8.2", "GND", "CS mide P- a través de 1 kΩ"),
        # 3V3
        ("U3.10", "SYS", "VIN del buck-boost desde SYS"), ("U3.1", "SYS", "EN a VIN: siempre encendido"),
        ("U3.2", "GND", "MODE bajo: ahorro de energía"), ("U3.6", "+3V3", "VOUT"), ("U3.4", "BB_FB", "FB"),
        ("R9.1", "+3V3", "FB alto"), ("R9.2", "BB_FB", "FB alto"), ("R10.1", "BB_FB", "FB bajo"), ("R10.2", "GND", "FB bajo"),
        ("L2.1", "BB_L1", "inductor L1"), ("L2.2", "BB_L2", "inductor L2"),
        # audio
        ("U5.7", "SYS", "VDD del amplificador desde SYS"), ("U5.8", "SYS", "VDD del amplificador desde SYS"),
        ("U5.4", "AMP_SD", "SD_MODE"), ("R14.1", "+3V3", "pull-up de SD_MODE"),
        ("U5.2", "GAIN", "GAIN_SLOT"), ("R15.1", "SYS", "GAIN_SLOT a VDD (6 dB)"), ("U5.17", "GND", "pad expuesto"),
        ("J2.1", "SPK_P", "altavoz"), ("J2.2", "SPK_N", "altavoz"),
        ("U6.5", "+3V3", "VDD del micrófono"), ("U6.2", "GND", "LR a GND: canal izquierdo"),
        # medidor, OLED, I2C
        ("U7.2", "BAT", "CELL mide la celda"), ("U7.3", "BAT", "VDD del medidor desde la celda"),
        ("U7.8", "I2C_SDA", "I2C del medidor"), ("U7.7", "I2C_SCL", "I2C del medidor"),
        ("J4.1", "GND", "OLED GND"), ("J4.2", "+3V3", "OLED VCC"), ("J4.3", "I2C_SCL", "OLED SCL"), ("J4.4", "I2C_SDA", "OLED SDA"),
        ("R17.1", "+3V3", "pull-up de SDA"), ("R17.2", "I2C_SDA", "pull-up de SDA"),
        ("R18.1", "+3V3", "pull-up de SCL"), ("R18.2", "I2C_SCL", "pull-up de SCL"),
        ("R16.1", "+3V3", "pull-up de ALRT"), ("R19.1", "+3V3", "pull-up de INT"),
    ]
    for who, want, why in rules:
        expect(who, want, why)
    vout = 0.5 * (1 + ohms(parts["R9"]["value"]) / ohms(parts["R10"]["value"]))
    if not 3.2 <= vout <= 3.4 or ohms(parts["R10"]["value"]) > 100e3:
        errs.append(f"divisor de FB: {vout:.2f} V (se esperaba 3,3 V) o R10 > 100 kΩ")

    n_pins = sum(1 for v in intent["intent"].values() if v != "NC")
    print(f"{len(comps)} componentes, {len(nets)} netas, {n_pins} pines conectados, "
          f"{len(rules) + len(esp)} reglas; 3V3 = {vout:.2f} V")
    if errs:
        print("\n".join(f"  ERROR {e}" for e in errs))
        return 1
    print("OK: netlist = descripción, sin netas de un pin, huellas existentes, BOM = fase 1, reglas eléctricas")
    return 0


if __name__ == "__main__":
    sys.exit(main())

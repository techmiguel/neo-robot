#!/usr/bin/env python3
"""
gen_schematic.py — Genera el esquemático de la placa compacta de NEO (kicad/NEO_Compact.kicad_sch).

Usa el motor de NEO Lite (../neo-lite/tools/gen_schematic.py): pieza, posición y pin -> neta, con
un tramo de hilo y una etiqueta por pin y comprobación de colisiones. Aquí solo cambian el
circuito, la biblioteca local (símbolos que KiCad no trae, copiados pin a pin de los datasheets y
contrastados con la biblioteca de LCSC) y el formato de hoja (A2).

Uso: python3 gen_schematic.py            (escribe en ../kicad; KICAD10_SYMBOL_DIR o KICAD9_SYMBOL_DIR)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "neo-lite", "tools"))
import gen_schematic as eng  # noqa: E402

eng.PROJECT = "NEO_Compact"
eng.KDIR = os.path.join(HERE, "..", "kicad")
eng.LOCAL_LIB = os.path.join(eng.KDIR, "lib", "NEO_Compact.kicad_sym")
eng._NS = eng.uuid.UUID("6c0e2d4a-1b7f-4c55-8f3e-4e454f436d70")   # espacio de nombres propio
P = eng.PROJECT
FP = "NEO_Compact"   # biblioteca local de huellas (tools/gen_footprints.py)

# ------------------------------------------------------------------ símbolos nuevos
# (nombre, referencia, huella, descripción, pines izquierda, pines derecha); pin = (número, nombre, tipo)
NEW_SYMBOLS = [
    ("TPS63802", "U", f"{FP}:Texas_DLA0010A_VSON-10_3x2mm_P0.5mm",
     "Buck-boost 2 A, VIN 1,3-5,5 V, VFB 500 mV (TI SLVSEU9D, Tabla 7-1)",
     [("10", "VIN", "power_in"), ("1", "EN", "input"), ("2", "MODE", "input"), ("5", "PG", "open_collector"),
      ("3", "AGND", "power_in"), ("8", "GND", "power_in")],
     [("9", "L1", "passive"), ("7", "L2", "passive"), ("6", "VOUT", "power_out"), ("4", "FB", "input")]),
    ("MAX17048", "U", f"{FP}:Maxim_TDFN-8-1EP_2x2mm_P0.5mm_EP1.2x0.8mm",
     "Fuel gauge ModelGauge 1S, I2C 0x36 (Maxim MAX17048, TDFN-8)",
     [("3", "VDD", "power_in"), ("2", "CELL", "input"), ("1", "CTG", "passive"), ("6", "QSTRT", "input"),
      ("4", "GND", "power_in"), ("9", "EP", "passive")],
     [("8", "SDA", "bidirectional"), ("7", "SCL", "input"), ("5", "~{ALRT}", "open_collector")]),
    ("FS8205A", "Q", "Package_TO_SOT_SMD:SOT-23-6",
     "Doble N-MOSFET 20 V de drenador común para protección de 1S (TECH PUBLIC FS8205A, SOT-23-6)",
     [("6", "G1", "passive"), ("1", "S1", "passive"), ("4", "G2", "passive"), ("3", "S2", "passive")],
     [("2", "D", "passive"), ("5", "D", "passive")]),
]


def ic_symbol(name, ref, fp, desc, left, right):
    """Texto .kicad_sym de un rectángulo con pines a izquierda y derecha (paso 2,54 mm)."""
    rows = max(len(left), len(right))
    h = 2.54 * (rows + 1)
    w = 15.24
    top = h / 2
    pins = ""
    for side, lst in (("L", left), ("R", right)):
        for i, (num, pname, typ) in enumerate(lst):
            y = top - 2.54 * (i + 1)
            x, ang = (-w / 2 - 2.54, 0) if side == "L" else (w / 2 + 2.54, 180)
            pins += (f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length 2.54)\n'
                     f'\t\t\t\t(name "{pname}" (effects (font (size 1.27 1.27))))\n'
                     f'\t\t\t\t(number "{num}" (effects (font (size 1.27 1.27))))\n\t\t\t)\n')

    def prop(k, v, y, hide=False):
        hd = " (hide yes)" if hide else ""
        return f'\t\t(property "{k}" "{v}" (at 0 {y:.2f} 0) (effects (font (size 1.27 1.27)){hd}))\n'
    return (f'\t(symbol "{name}"\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
            + prop("Reference", ref, top + 1.27) + prop("Value", name, -top - 1.27)
            + prop("Footprint", fp, 0, True) + prop("Datasheet", "", 0, True)
            + prop("Description", f"[NEO Compact] {desc}", 0, True)
            + f'\t\t(symbol "{name}_0_1"\n\t\t\t(rectangle (start {-w / 2:.2f} {top:.2f}) (end {w / 2:.2f} {-top:.2f})\n'
            '\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n'
            f'\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n')


def write_local_lib():
    eng.write_local_lib()   # copias con cambio de tipo de pin (MAX98357A, de NEO Lite)
    text = open(eng.LOCAL_LIB, encoding="utf-8").read().rstrip()
    assert text.endswith(")")
    text = text[:-1] + "".join(ic_symbol(*s) for s in NEW_SYMBOLS) + ")\n"
    open(eng.LOCAL_LIB, "w", encoding="utf-8").write(text)
    eng._libs.pop(P, None)
    eng._texts.pop(P, None)
    open(os.path.join(eng.KDIR, "fp-lib-table"), "w").write(
        f'(fp_lib_table\n\t(version 7)\n\t(lib (name "{FP}") (type "KiCad") '
        f'(uri "${{KIPRJMOD}}/lib/{FP}.pretty") (options "") (descr "Huellas generadas de la placa compacta"))\n)\n')


class Sheet(eng.Sheet):
    RES = {"22": "C25092", "5.1k": "C25905", "10k": "C25744", "4.7k": "C25900", "470k": "C25790", "0": "C17168",
           "2.2k": "C25879", "100": "C25076", "1k": "C11702", "56k": "C25796"}
    CAP = {"100nF": ("C1525", "Capacitor_SMD:C_0402_1005Metric"),
           "47nF": ("C272875", "Capacitor_SMD:C_0402_1005Metric"),
           "1uF": ("C52923", "Capacitor_SMD:C_0402_1005Metric"),
           "4.7uF": ("C23733", "Capacitor_SMD:C_0402_1005Metric"),
           "10uF": ("C15850", "Capacitor_SMD:C_0805_2012Metric"),
           "22uF": ("C59461", "Capacitor_SMD:C_0603_1608Metric")}

    def render(self, title):
        return super().render(title).replace('(paper "A3")', '(paper "A2")').replace('(rev "C")', '(rev "A")')


# ------------------------------------------------------------------ circuito
def build():
    g = Sheet()

    # ===== Entrada USB-C (x 20-135, y 30-130) =====
    g.text(20, 22, "ENTRADA USB-C (CARGA, FLASHEO Y CONSOLA)", 2.0)
    usb = {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
           "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
           "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DN", "B7": "USB_DN",
           "A8": "NC", "B8": "NC"}
    if any(p["num"] == "SH" for p in eng.sym_pins("Connector", "USB_C_Receptacle_USB2.0_16P")):
        usb["SH"] = usb.pop("S1")   # KiCad 10 llama SH al blindaje; KiCad 9, S1
    g.part("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "USB-C", 40.64, 76.2, usb,
           fp="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", lcsc="C165948", mpn="TYPE-C-31-M-12",
           desc="Receptáculo USB-C 16P, solo USB 2.0 (HRO TYPE-C-31-M-12)")
    g.R("R1", "5.1k", 76.2, 111.76, "CC1", "GND", desc="CC1 a GND: sumidero USB-C")
    g.R("R2", "5.1k", 88.9, 111.76, "CC2", "GND", desc="CC2 a GND: sumidero USB-C")
    g.part("Power_Protection:USBLC6-2SC6", "D1", "USBLC6-2SC6", 109.22, 76.2,
           {"1": "USB_DP", "6": "USB_DP", "3": "USB_DN", "4": "USB_DN", "5": "VBUS", "2": "GND"},
           lcsc="C7519", mpn="USBLC6-2SC6", desc="Protección ESD de D+/D- y VBUS (ST)")
    g.R("R12", "22", 76.2, 139.7, "USB_DP", "ESP_DP", rot=90, desc="Serie en D+ junto al módulo (Espressif: 22-33 Ω)")
    g.R("R13", "22", 76.2, 154.94, "USB_DN", "ESP_DN", rot=90, desc="Serie en D- junto al módulo (Espressif: 22-33 Ω)")
    g.flag("VBUS", 127.0, 35.56)
    g.flag("GND", 116.84, 35.56)
    g.text(20, 168, "R1/R2 de 5,1 kΩ: sin ellas un cargador USB-C no entrega 5 V.\n"
           "D+/D- (protegidas por D1) van a GPIO20/GPIO19: descarga y consola por el\n"
           "USB-Serial-JTAG del ESP32-S3, sin puente USB-UART. Sin fusible: la carga pide hasta 2,4 A.")

    # ===== Cargador con power path (x 150-300, y 30-150) =====
    g.text(150, 22, "CARGADOR BQ25601 CON POWER PATH (1S, 2,04 A POR DEFECTO)", 2.0)
    g.part("Battery_Management:BQ25601", "U1", "BQ25601", 210.82, 81.28,
           {"24": "VBUS", "1": "VBUS", "23": "PMID", "19": "CHG_SW", "20": "CHG_SW", "21": "CHG_BTST",
            "22": "REGN", "15": "SYS", "16": "SYS", "13": "BAT", "14": "BAT", "11": "CHG_TS",
            "2": "CHG_PSEL", "9": "GND", "12": "NC", "5": "I2C_SCL", "6": "I2C_SDA", "7": "CHG_INT",
            "3": "NC", "4": "CHG_STAT", "8": "NC", "10": "NC", "17": "GND", "18": "GND", "25": "GND"},
           fp="Package_DFN_QFN:Texas_RTW_WQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm",   # vías térmicas propias en la fase 4 (las de 0,2 mm tienen suplemento)
           lcsc="C468236", mpn="BQ25601RTWR",
           desc="Cargador conmutado 1S 3 A con power path NVDC, I2C 0x6B (TI SLUSCK5A)")
    g.C("C1", "1uF", 160.02, 45.72, "VBUS", "GND", desc="VBUS de U1")
    g.C("C2", "10uF", 170.18, 45.72, "PMID", "GND", desc="PMID de U1")
    g.R("R5", "10k", 160.02, 124.46, "CHG_PSEL", "GND", desc="PSEL bajo: límite de entrada 2,4 A (Tabla 9-1)")
    g.part("Device:L", "L1", "1uH", 254.0, 45.72, {"1": "CHG_SW", "2": "SYS"},
           fp=f"{FP}:L_TDK_VLS4012HBX", lcsc="C5159361", mpn="VLS4012HBX-1R0M",
           desc="1 µH, 6,8 A (−30 % L), 53 mΩ, 1,2 mm de alto: cabe bajo la OLED (TDK)")
    g.C("C6", "47nF", 264.16, 45.72, "CHG_BTST", "CHG_SW", desc="Bootstrap BTST-SW (datasheet: 47 nF)")
    g.C("C3", "10uF", 274.32, 45.72, "SYS", "GND", desc="SYS de U1")
    g.C("C4", "10uF", 284.48, 45.72, "SYS", "GND", desc="SYS de U1")
    g.C("C5", "10uF", 254.0, 76.2, "BAT", "GND", desc="BAT de U1, junto al pin")
    g.C("C7", "4.7uF", 264.16, 76.2, "REGN", "GND", desc="REGN de U1")
    g.R("R3", "10k", 274.32, 76.2, "REGN", "CHG_TS", desc="TS sin termistor: 10 k de REGN a TS (datasheet)")
    g.R("R4", "10k", 284.48, 76.2, "CHG_TS", "GND", desc="TS sin termistor: 10 k de TS a GND (datasheet)")
    g.R("R6", "2.2k", 254.0, 106.68, "SYS", "LED_STAT", desc="Serie del LED de carga")
    g.part("Device:LED", "D2", "ROJO", 269.24, 106.68, {"2": "LED_STAT", "1": "CHG_STAT"},
           fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286", desc="LED de carga: STAT bajo = cargando")
    g.R("R19", "10k", 284.48, 106.68, "+3V3", "CHG_INT", desc="Pull-up de INT (salida de drenador abierto)")
    g.flag("SYS", 294.64, 35.56)
    g.text(150, 140, "Sin firmware, U1 carga solo (modo por defecto): 2,04 A, 4,208 V, temporizador de 10 h.\n"
           "SYS alimenta a NEO: con USB, al menos 3,5 V aunque la batería esté vacía (power path).\n"
           "El firmware puede leer el estado y cambiar la corriente por I2C (0x6B) y atender INT en GPIO4.\n"
           "PG, QON y NC sin conectar: QON tiene pull-up interno de 200 k (datasheet, pin QON).")

    # ===== Protección del pack y medidor (x 150-300, y 170-280) =====
    g.text(150, 162, "BATERÍA: PROTECCIÓN DW01A + FS8205A Y MEDIDOR MAX17048", 2.0)
    g.part("Battery_Management:DW01A", "U2", "DW01A", 185.42, 210.82,
           {"5": "DW_VCC", "6": "BATN", "1": "DW_OD", "3": "DW_OC", "2": "DW_CS", "4": "NC"},
           lcsc="C351410", mpn="DW01A", desc="Protección de celda Li-ion: sobrecarga, sobredescarga, sobrecorriente")
    g.part(f"{P}:FS8205A", "Q1", "FS8205A", 236.22, 210.82,
           {"6": "DW_OD", "1": "BATN", "4": "DW_OC", "3": "GND", "2": "FET_D", "5": "FET_D"},
           lcsc="C2830320", mpn="FS8205A", desc="Doble N-MOSFET de protección: Q1A descarga, Q1B carga")
    g.R("R7", "100", 160.02, 243.84, "BAT", "DW_VCC", desc="VCC del DW01A (filtro RC con C8)")
    g.C("C8", "100nF", 170.18, 243.84, "DW_VCC", "BATN", desc="VCC del DW01A, al negativo de la celda")
    g.R("R8", "1k", 180.34, 243.84, "DW_CS", "GND", desc="CS del DW01A a P- (GND de la placa)")
    g.part("Connector_Generic:Conn_01x02", "J3", "BATERÍA", 284.48, 182.88, {"1": "BAT", "2": "BATN"},
           fp="Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", in_bom=False,
           desc="Pack 3 × 18650 en paralelo: 1 = BAT+ (B+), 2 = BAT- (B-). JST XH polarizado, 3 A, cara inferior")
    g.part(f"{P}:MAX17048", "U7", "MAX17048", 254.0, 254.0,
           {"3": "BAT", "2": "BAT", "1": "GND", "6": "GND", "4": "GND", "9": "GND",
            "8": "I2C_SDA", "7": "I2C_SCL", "5": "GAUGE_ALRT"},
           lcsc="C2682616", mpn="MAX17048G+T10", desc="Fuel gauge 1S por I2C (0x36)")
    g.C("C19", "1uF", 205.74, 254.0, "BAT", "GND", desc="VDD de U7")
    g.C("C16", "100nF", 215.9, 254.0, "BAT", "GND", desc="VDD de U7")
    g.R("R16", "10k", 292.1, 236.22, "+3V3", "GAUGE_ALRT", desc="Pull-up de ALRT (drenador abierto) a GPIO5")
    g.flag("BAT", 294.64, 162.56)
    g.flag("BATN", 294.64, 203.2)
    g.flag("DW_VCC", 190.5, 236.22)   # alimentada desde BAT a través del filtro R7/C8
    g.text(150, 278, "Protección en el negativo: GND de la placa = P-; BATN = negativo de las celdas.\n"
           "Q1A (G1 = OD) corta la descarga y Q1B (G2 = OC) la carga; drenadores comunes (FET_D).\n"
           "U7 mide la celda entre BAT y GND (incluye la caída de Q1, unos mΩ). CTG y QSTRT a GND.")

    # ===== 3V3 con buck-boost (x 20-135, y 190-280) =====
    g.text(20, 190, "3V3: BUCK-BOOST TPS63802 (SYS 3,0-4,2 V -> 3,3 V, 2 A)", 2.0)
    g.part(f"{P}:TPS63802", "U3", "TPS63802", 63.5, 228.6,
           {"10": "SYS", "1": "SYS", "2": "GND", "5": "NC", "3": "GND", "8": "GND",
            "9": "BB_L1", "7": "BB_L2", "6": "+3V3", "4": "BB_FB"},
           lcsc="C2845237", mpn="TPS63802DLAR", desc="Buck-boost 2 A, IQ 11 µA (TI SLVSEU9D)")
    g.part("Device:L", "L2", "0.47uH", 30.48, 254.0, {"1": "BB_L1", "2": "BB_L2"},
           fp="Inductor_SMD:L_1008_2520Metric", lcsc="C54431896", mpn="CYA252012-0.47UH",
           desc="0,47 µH, 3,7 A: inductor del buck-boost (datasheet: 0,47 µH)")
    g.C("C9", "10uF", 45.72, 254.0, "SYS", "GND", desc="Entrada de U3")
    g.C("C10", "22uF", 96.52, 210.82, "+3V3", "GND", desc="Salida de U3")
    g.C("C11", "22uF", 106.68, 210.82, "+3V3", "GND", desc="Salida de U3")
    g.R("R9", "56k", 96.52, 241.3, "+3V3", "BB_FB", desc="FB alto: 3,30 V con R10 (ecuación 3 del datasheet)")
    g.R("R10", "10k", 106.68, 241.3, "BB_FB", "GND", desc="FB bajo (datasheet: R2 ≤ 100 kΩ)")
    g.text(20, 276, "VOUT = 0,5 V × (1 + R9/R10) = 0,5 × 6,6 = 3,30 V (50 µA por el divisor).\n"
           "MODE a GND: ahorro de energía en reposo. "
           "EN a SYS: siempre encendido. 2 A con VIN >= 2,3 V.")

    # ===== ESP32-S3 (x 320-450, y 30-200) =====
    g.text(320, 22, "ESP32-S3-WROOM-1-N16R8 (ANTENA PCB FUERA DEL BORDE)", 2.0)
    esp = {"1": "GND", "40": "GND", "41": "GND", "2": "+3V3", "3": "EN", "27": "BOOT",
           # audio e I2C en la fila superior del módulo (GPIO9–14, 21, 47, 48), la que mira a
           # los componentes: la columna izquierda queda contra el borde y no se puede rutear
           "21": "MIC_WS", "20": "MIC_SCK", "22": "MIC_SD",
           "23": "SPK_BCLK", "24": "SPK_LRCK", "25": "SPK_DIN", "19": "AMP_SD",
           "18": "I2C_SDA", "17": "I2C_SCL", "13": "ESP_DN", "14": "ESP_DP",
           "4": "CHG_INT", "5": "GAUGE_ALRT",
           "28": "NC", "29": "NC", "30": "NC", "26": "NC", "16": "NC"}
    for pin in ("6", "7", "8", "9", "10", "11", "12", "15", "31", "32", "33", "34", "35", "36",
                "37", "38", "39"):
        esp[pin] = "NC"
    g.part("RF_Module:ESP32-S3-WROOM-1", "U4", "ESP32-S3-WROOM-1-N16R8", 370.84, 99.06, esp,
           lcsc="C2913202", mpn="ESP32-S3-WROOM-1-N16R8",
           desc="Módulo Wi-Fi/BLE ESP32-S3, flash 16 MB, PSRAM octal 8 MB, antena PCB integrada")
    g.C("C12", "10uF", 332.74, 38.1, "+3V3", "GND", desc="Junto al pin 3V3 de U4")
    g.C("C13", "100nF", 342.9, 38.1, "+3V3", "GND", desc="Junto al pin 3V3 de U4")
    g.R("R11", "10k", 330.2, 157.48, "+3V3", "EN", desc="EN: RC de arranque (10 kΩ / 1 µF)")
    g.C("C17", "1uF", 340.36, 157.48, "EN", "GND", desc="EN: RC de arranque")
    g.part("Switch:SW_Push", "SW1", "RESET", 360.68, 157.48, {"1": "EN", "2": "GND"},
           fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", lcsc="C318884", desc="Pulsador RESET (EN)")
    g.part("Switch:SW_Push", "SW2", "BOOT", 388.62, 157.48, {"1": "BOOT", "2": "GND"},
           fp="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", lcsc="C318884",
           desc="Pulsador BOOT (GPIO0); también pulsador de usuario del firmware")
    for i, net in enumerate(("SYS", "+3V3", "GND")):
        g.TP(f"TP{i + 1}", net, 327.66 + 16.51 * i, 172.72)
    g.text(320, 185, "GPIO45/46: pines de arranque, sin carga. GPIO35-37: PSRAM octal.\n"
           "GPIO19/20: USB nativo. OLED, cargador y medidor en el mismo I2C (GPIO2 SDA, GPIO42 SCL).\n"
           "GPIO4: INT del cargador. GPIO5: ALRT del medidor.")

    # ===== Audio (x 320-450, y 210-290) =====
    g.text(320, 207, "AMPLIFICADOR I2S MAX98357A (DESDE SYS, SIN ELEVADOR A 5 V)", 2.0)
    g.part(f"{P}:MAX98357A", "U5", "MAX98357A", 360.68, 243.84,
           {"1": "SPK_DIN", "16": "SPK_BCLK", "14": "SPK_LRCK", "4": "AMP_SD", "2": "GAIN",
            "3": "GND", "11": "GND", "15": "GND", "17": "GND", "7": "SYS", "8": "SYS",
            "5": "NC", "6": "NC", "12": "NC", "13": "NC", "9": "SPK_P", "10": "SPK_N"},
           lcsc="C910544", mpn="MAX98357AETE+T", desc="DAC I2S + amplificador clase D sin filtro, VDD 2,5-5,5 V")
    g.C("C18", "10uF", 393.7, 220.98, "SYS", "GND", desc="VDD de U5")
    g.C("C14", "100nF", 403.86, 220.98, "SYS", "GND", desc="VDD de U5")
    g.R("R14", "470k", 414.02, 220.98, "+3V3", "AMP_SD", desc="SD_MODE: alta impedancia en GPIO40 = (L+R)/2")
    g.R("R15", "0", 424.18, 220.98, "SYS", "GAIN", desc="GAIN_SLOT a VDD: ganancia de 6 dB")
    g.part("Connector_Generic:Conn_01x02", "J2", "ALTAVOZ 8 Ω", 434.34, 254.0, {"1": "SPK_P", "2": "SPK_N"},
           fp="Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", in_bom=False,
           desc="Altavoz 8 Ω (OUTP, OUTN de U5), JST PH THT soldado a mano en la cara inferior")
    g.text(388.62, 265, "Salidas sin filtro: pistas anchas y juntas hasta J2.\n"
           "Potencia menor que a 5 V: calcular en la fase 6.")

    # ===== Micrófono y OLED (x 470-580) =====
    g.text(470, 22, "MICRÓFONO ICS-43434 (I2S, CANAL IZQUIERDO)", 2.0)
    g.part("Sensor_Audio:ICS-43434", "U6", "ICS-43434", 513.08, 60.96,
           {"5": "+3V3", "3": "GND", "2": "GND", "1": "MIC_WS", "4": "MIC_SCK", "6": "MIC_SD"},
           lcsc="C5656610", mpn="ICS-43434", desc="Micrófono MEMS I2S de puerto inferior (TDK InvenSense)")
    g.C("C15", "100nF", 492.76, 81.28, "+3V3", "GND", desc="VDD de U6, junto al pin")
    g.text(470, 95, "LR a GND: canal izquierdo (ONLY_LEFT, como el INMP441).\n"
           "Puerto inferior: agujero en el PCB bajo U6, frente a la abertura de la caja.")
    g.text(470, 110, "OLED (MÓDULO SOLDADO A LA PLACA)", 2.0)
    g.part("Connector_Generic:Conn_01x04", "J4", "OLED", 487.68, 137.16,
           {"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"},
           fp="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", in_bom=False,
           desc="Módulo OLED SSD1306 0,96\" I2C (0x3C) soldado por sus 4 pines: GND, VCC, SCL, SDA "
                "(de izquierda a derecha con la pantalla de frente, comprobado en el módulo)")
    g.R("R17", "4.7k", 508.0, 124.46, "+3V3", "I2C_SDA", desc="Pull-up de SDA")
    g.R("R18", "4.7k", 518.16, 124.46, "+3V3", "I2C_SCL", desc="Pull-up de SCL")
    for i in range(2):
        g.part("Mechanical:MountingHole", f"H{i + 1}", "M2", 477.52 + 10.16 * i, 175.26, {},
               fp="MountingHole:MountingHole_2.2mm_M2", in_bom=False, desc="Taladro de montaje M2")
    g.text(470, 185, "I2C compartido: OLED 0x3C, MAX17048 0x36, BQ25601 0x6B.\n"
           "J2 (altavoz), J3 (batería) y J4 (OLED) se sueldan a mano; J2 y J3 en la cara inferior.")
    return g


def main():
    os.makedirs(eng.KDIR, exist_ok=True)
    os.makedirs(os.path.join(HERE, "..", "docs", "data"), exist_ok=True)
    write_local_lib()
    g = build()
    if g.errors:
        print("\n".join(g.errors))
        raise SystemExit(f"{len(g.errors)} colisiones: no se escribe el esquemático")
    out = os.path.join(eng.KDIR, f"{P}.kicad_sch")
    open(out, "w", encoding="utf-8").write(g.render("NEO Compact — ESP32-S3, micrófono, OLED, audio y batería"))
    json.dump({"intent": g.intent, "parts": g.parts}, open(os.path.join(HERE, "..", "docs", "data",
              "intent_schematic.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    eng.write_project()
    print(f"{out}: {len(g.parts)} piezas, {len(g.intent)} pines")


if __name__ == "__main__":
    sys.exit(main())

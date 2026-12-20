#!/usr/bin/env python3
"""
bom_fase1.py — BOM preliminar de la placa compacta de NEO y coste en JLCPCB (fase 1).

  python3 bom_fase1.py [--offline]

Usa el buscador de NEO Lite (hardware/neo-lite/tools/jlc_search.py) con su propia caché
(docs/data/jlc_cache.json de esta placa) y escribe docs/data/bom_fase1.csv y el desglose de
coste en la salida estándar. Las tarifas de PCBA son las de bom_fase1.py de NEO Lite. Precio y
stock son una instantánea. Los pasivos de los bloques nuevos llevan los valores de la aplicación
típica de cada datasheet; los definitivos se fijan en el esquemático (fase 2).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "neo-lite", "tools"))
import jlc_search  # noqa: E402

jlc_search.CACHE = os.path.join(HERE, "..", "docs", "data", "jlc_cache.json")
import bom_fase1 as lite  # noqa: E402  (tarifas y cálculo de NEO Lite)

lite.__file__ = __file__  # main() escribe el CSV junto a su __file__: el de esta placa, no el de NEO Lite

# (designadores, valor/función, huella, LCSC, juntas por pieza, nota)
lite.BOM = [
    # --- Entrada USB-C (de NEO Lite, sin LDO ni fusible) ---
    ("J1", "USB-C 16P (solo USB 2.0)", "HRO TYPE-C-31-M-12", "C165948", 20, "Carga, flasheo y consola por el USB nativo"),
    ("R1,R2", "5,1 kΩ 1 %", "0402", "C25905", 2, "CC1/CC2 a GND: sumidero"),
    ("D1", "USBLC6-2SC6 (ST)", "SOT-23-6", "C7519", 6, "ESD en D+/D- y VBUS"),
    # --- Cargador con power path ---
    ("U1", "BQ25601 (TI), cargador conmutado 1S 3 A, I2C, NVDC", "WQFN-24 4 × 4", "C468236", 25,
     "Carga sola sin firmware (modo por defecto): ICHG 2,04 A, timer 10 h; SYS ≥ 3,5 V con USB"),
    ("L1", "1 µH, TDK VLS4012HBX (6,8 A −30 % L)", "4 × 4 × 1,2 mm", "C5159361", 2,
     "Inductor del cargador (ISAT > ICHG + rizado/2); 1,2 mm para caber bajo la OLED (fase 3)"),
    ("C1", "1 µF X5R", "0402", "C52923", 2, "VBUS"),
    ("C2,C3,C4,C5", "10 µF 25 V X5R", "0805", "C15850", 2, "PMID, SYS ×2, BAT"),
    ("C6", "47 nF X7R", "0402", "C272875", 2, "BTST"),
    ("C7", "4,7 µF X5R", "0402", "C23733", 2, "REGN"),
    ("R3,R4", "10 kΩ 1 %", "0402", "C25744", 2, "TS sin termistor: 10 k REGN-TS y 10 k TS-GND (datasheet)"),
    ("R5", "10 kΩ 1 %", "0402", "C25744", 2, "PSEL a GND: límite de entrada 2,4 A (alto = 500 mA)"),
    ("D2", "LED rojo", "0603", "C2286", 2, "STAT: cargando"),
    ("R6", "2,2 kΩ 1 %", "0402", "C25879", 2, "Serie del LED de STAT"),
    # --- Protección del pack (3 × 18650 en paralelo = 1S) ---
    ("U2", "DW01A, protección de celda Li-ion", "SOT-23-6", "C351410", 6, "Sobrecarga, sobredescarga, sobrecorriente"),
    ("Q1", "FS8205A, doble N-MOSFET 20 V", "SOT-23-6 / TSSOP-8", "C2830320", 6, "Interruptores de carga y descarga"),
    ("R7", "100 Ω 1 %", "0402", "C25076", 2, "VCC del DW01A (con C8)"),
    ("C8", "100 nF X7R", "0402", "C1525", 2, "VCC del DW01A"),
    ("R8", "1 kΩ 1 %", "0402", "C11702", 2, "CS del DW01A"),
    # --- 3,3 V con buck-boost ---
    ("U3", "TPS63802 (TI), buck-boost 2 A", "VSON-10 2 × 3", "C2845237", 11,
     "3,3 V estables de 4,2 a 3,0 V; 2 A con VIN ≥ 2,3 V; IQ 11 µA"),
    ("L2", "0,47 µH 3,7 A", "1008", "C54431896", 2, "Inductor del buck-boost"),
    ("C9", "10 µF 25 V X5R", "0805", "C15850", 2, "Entrada de U3"),
    ("C10,C11", "22 µF 6,3 V X5R", "0603", "C59461", 2, "Salida de U3"),
    ("R9", "56 kΩ 1 %", "0402", "C25796", 2, "FB alto: 0,5 V × (1 + 56/10) = 3,30 V (preferida, sin tarifa)"),
    # --- ESP32-S3 (de NEO Lite) ---
    ("U4", "ESP32-S3-WROOM-1-N16R8", "Módulo 25,5 × 18 mm", "C2913202", 41, "Flash 16 MB, PSRAM 8 MB, antena fuera del borde"),
    ("C12", "10 µF 25 V X5R", "0805", "C15850", 2, "3V3 del módulo"),
    ("C13,C14,C15,C16", "100 nF X7R", "0402", "C1525", 2, "Desacoplo de U4, U5, U6, U7"),
    ("R11", "10 kΩ 1 %", "0402", "C25744", 2, "EN: RC de arranque"),
    ("C17", "1 µF X5R", "0402", "C52923", 2, "EN: RC de arranque"),
    ("SW1,SW2", "Pulsador 5,1 × 5,1 mm", "SMD 4P", "C318884", 4, "RESET y BOOT"),
    ("R12,R13", "22 Ω 1 %", "0402", "C25092", 2, "Serie en D+/D-"),
    # --- Audio: amplificador desde la batería ---
    ("U5", "MAX98357AETE+T", "TQFN-16 3 × 3", "C910544", 17, "I2S + clase D; VDD 2,5–5,5 V: va a SYS, sin elevador a 5 V"),
    ("C18", "10 µF 25 V X5R", "0805", "C15850", 2, "VDD de U5"),
    ("R14", "470 kΩ 1 %", "0402", "C25790", 2, "SD_MODE"),
    ("R15", "0 Ω", "0402", "C17168", 2, "GAIN_SLOT"),
    # --- Micrófono en la placa ---
    ("U6", "ICS-43434 (TDK), micrófono MEMS I2S", "LGA 3,5 × 2,65 mm", "C5656610", 6,
     "Sucesor del INMP441, puerto inferior: agujero en el PCB frente a la abertura de la caja"),
    # --- Medidor de batería ---
    ("U7", "MAX17048G+T10, fuel gauge ModelGauge", "TDFN-8 2 × 2", "C2682616", 9, "Porcentaje de carga por I2C (0x36)"),
    ("C19", "1 µF X5R", "0402", "C52923", 2, "CELL / VDD de U7"),
    ("R10,R16,R19", "10 kΩ 1 %", "0402", "C25744", 2, "FB bajo de U3; pull-ups de ALRT (medidor) e INT (cargador)"),
    # --- I2C (OLED, cargador, medidor) ---
    ("R17,R18", "4,7 kΩ 1 %", "0402", "C25900", 2, "Pull-ups de SDA/SCL"),
]
lite.DNP = []
lite.HAND = [("J2", "JST PH 2P THT vertical", "Altavoz 8 Ω, en la cara inferior; LCSC C131337 (B2B-PH-K-S)"),
             ("J3", "JST XH 2P THT, 3 A", "BAT+ y BAT− del pack de 3 × 18650 en paralelo (fuera del PCB), en la cara inferior; LCSC C158012"),
             ("—", "OLED SSD1306 0,96\" (módulo)", "Soldada por sus 4 pines a la placa")]
lite.ALT = [("U1 → ETA6003", "C5455585", "cargador conmutado 2 A con power path, sin I2C; más barato, datasheet más pobre"),
            ("U1 → BQ24074", "C54313", "lineal 1,5 A con power path; más simple, pero ~2 W de calor a 1,5 A"),
            ("U7 → CW2015", "C881838", "fuel gauge más barato; necesita el perfil de la celda"),
            ("U3 → TPS63020", "C15483", "buck-boost de 4 A de pico, QFN-14 más grande")]

if __name__ == "__main__":
    lite.main(*sys.argv[1:])

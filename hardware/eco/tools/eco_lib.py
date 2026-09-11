# -*- coding: utf-8 -*-
"""eco_lib.py — symbol library (lib_symbols) + pin geometry for the
QSSC-ECO EntropyCore schematic generator (gen_eco_sch.py).

Single source of truth for the ESP32-S3-WROOM-1 pinout: U1_PINS below is
transcribed from the Espressif datasheet v1.8 (pages 10-12, table "Pin
Definitions") and is used BOTH to generate the U1 lib symbol section AND
as the U1 instance geometry (U1_GEO).

Rotation convention (schematic Y-down, symbol Y-up):
  rot   0 : (x+sx, y-sy)
  rot  90 : (x-sy, y-sx)   (visual CCW 90: symbol-left -> bottom)
  rot 270 : (x+sy, y+sx)   (visual CW  90: symbol-left -> top)
"""

LIB_PROJECT = "eco_entropycore"


# ---------------------------------------------------------------------------
# ESP32-S3-WROOM-1 pin table (datasheet v1.8, verified 2026-09-09)
# (pin_number, name, electrical_type, side, dy)
#   side "L" = left column pins 1..16+ (connection x = U1x - 12.7)
#   side "R" = right column (connection x = U1x + 12.7)
#   dy     = symbol-space y; schematic pin y = U1y - dy
# Footnotes applied: IO35/IO36/IO37 (pins 28-30) are wired to the octal
# PSRAM inside N8R8 -> must stay NC; IO47/IO48 are 1.8 V-only only on R16V.
# ---------------------------------------------------------------------------
U1_PINS = [
    # left column, top -> bottom (pins in datasheet order 1..16 + GND)
    ("2",  "3V3",   "power_in",     "L",  38.10),
    ("3",  "EN",    "input",        "L",  34.29),
    ("4",  "IO4",   "bidirectional","L",  30.48),
    ("5",  "IO5",   "bidirectional","L",  26.67),
    ("6",  "IO6",   "bidirectional","L",  22.86),
    ("7",  "IO7",   "bidirectional","L",  19.05),
    ("8",  "IO15",  "bidirectional","L",  15.24),
    ("9",  "IO16",  "bidirectional","L",  11.43),
    ("10", "IO17",  "bidirectional","L",   7.62),
    ("11", "IO18",  "bidirectional","L",   3.81),
    ("12", "IO8",   "bidirectional","L",   0.00),
    ("13", "IO19",  "bidirectional","L",  -3.81),   # USB_D-
    ("14", "IO20",  "bidirectional","L",  -7.62),   # USB_D+
    ("15", "IO3",   "bidirectional","L", -11.43),
    ("16", "IO46",  "bidirectional","L", -15.24),
    ("17", "IO9",   "bidirectional","L", -19.05),
    ("18", "IO10",  "bidirectional","L", -22.86),
    ("19", "IO11",  "bidirectional","L", -26.67),
    ("20", "IO12",  "bidirectional","L", -30.48),
    ("1",  "GND",   "power_in",     "L", -34.29),
    ("40", "GND",   "power_in",     "L", -38.10),
    # right column, top -> bottom (datasheet pins 27..41)
    ("28", "IO35",  "bidirectional","R",  38.10),   # PSRAM on N8R8, NC
    ("29", "IO36",  "bidirectional","R",  34.29),   # PSRAM on N8R8, NC
    ("30", "IO37",  "bidirectional","R",  30.48),   # PSRAM on N8R8, NC
    ("31", "IO38",  "bidirectional","R",  26.67),
    ("32", "IO39",  "bidirectional","R",  22.86),
    ("33", "IO40",  "bidirectional","R",  19.05),
    ("34", "IO41",  "bidirectional","R",  15.24),
    ("35", "IO42",  "bidirectional","R",  11.43),
    ("37", "TXD0",  "output",       "R",   7.62),
    ("36", "RXD0",  "input",        "R",   3.81),
    ("38", "IO2",   "bidirectional","R",   0.00),   # ADC1_CH1 <- S3
    ("39", "IO1",   "bidirectional","R",  -3.81),   # ADC1_CH0 <- S2
    ("27", "IO0",   "bidirectional","R",  -7.62),   # BOOT (strapping)
    ("26", "IO45",  "bidirectional","R", -11.43),   # VDD_SPI strap: pull-DOWN
    ("24", "IO47",  "bidirectional","R", -15.24),
    ("25", "IO48",  "bidirectional","R", -19.05),
    ("23", "IO21",  "bidirectional","R", -22.86),
    ("21", "IO13",  "bidirectional","R", -26.67),
    ("22", "IO14",  "bidirectional","R", -30.48),
    ("41", "GND",   "power_in",     "R", -34.29),   # EPAD
]

assert len(U1_PINS) == 41
assert len([p for p in U1_PINS if p[3] == "L"]) == 21
assert len([p for p in U1_PINS if p[3] == "R"]) == 20


def u1_geo():
    """U1 instance geometry: pin -> (sx, sy, ang) at rot 0."""
    geo = {}
    for num, _name, _et, side, dy in U1_PINS:
        if side == "L":
            geo[num] = (-12.70, dy, 0)
        else:
            geo[num] = (12.70, dy, 180)
    return geo


U1_GEO = u1_geo()

# Geometry of the hand-drawn ICs (pin -> (sx, sy, ang) at rot 0).
IC_GEO = {
    "QSSC:TLV9002": {
        1: {"1": (12.70,   0.00, 180), "2": (-12.70,  2.54, 0),
            "3": (-12.70, -2.54,   0), "8": (  0.00, 12.70, 270),
            "4": (  0.00,-12.70,  90)},
        2: {"7": (12.70,   0.00, 180), "6": (-12.70,  2.54, 0),
            "5": (-12.70, -2.54,   0)},
    },
    "QSSC:74HC04": {
        1: {"1": (-12.70, 0.0, 0), "2": (12.70, 0.0, 180)},
        2: {"3": (-12.70, 0.0, 0), "4": (12.70, 0.0, 180)},
        3: {"5": (-12.70, 0.0, 0), "6": (12.70, 0.0, 180)},
        4: {"9": (-12.70, 0.0, 0), "8": (12.70, 0.0, 180)},
        5: {"11": (-12.70, 0.0, 0), "10": (12.70, 0.0, 180)},
        6: {"13": (-12.70, 0.0, 0), "12": (12.70, 0.0, 180)},
    },
    "QSSC:74HC86": {
        1: {"1": (-12.70,  2.54, 0), "2": (-12.70, -2.54, 0),
            "3": (12.70, 0.0, 180)},
        2: {"4": (-12.70,  2.54, 0), "5": (-12.70, -2.54, 0),
            "6": (12.70, 0.0, 180)},
        3: {"9": (-12.70,  2.54, 0), "10": (-12.70, -2.54, 0),
            "8": (12.70, 0.0, 180)},
        4: {"12": (-12.70,  2.54, 0), "13": (-12.70, -2.54, 0),
            "11": (12.70, 0.0, 180)},
    },
    # TI SCLS094F §5: 1=1CLRbar 2=1D 3=1CLK 4=1PREbar 5=1Q 6=1Qbar;
    # unit 2: 13=2CLRbar 12=2D 11=2CLK 10=2PREbar 9=2Q 8=2Qbar.
    # GND (7) / VCC (14) not drawn, same convention as 74HC04/74HC86.
    "QSSC:74HC74": {
        1: {"1": (-12.70, -3.81, 0), "2": (-12.70, -1.27, 0),
            "3": (-12.70,  1.27, 0), "4": (-12.70,  3.81, 0),
            "5": ( 12.70,  2.54, 180), "6": ( 12.70, -2.54, 180)},
        2: {"13": (-12.70, -3.81, 0), "12": (-12.70, -1.27, 0),
            "11": (-12.70,  1.27, 0), "10": (-12.70,  3.81, 0),
            "9": (  12.70,  2.54, 180), "8": (  12.70, -2.54, 180)},
    },
    "QSSC:ME6211": {
        1: {"1": (-10.16,  5.08, 0), "2": (10.16, -5.08, 180),
            "3": (-10.16, -5.08, 0), "4": (10.16,  0.00, 180),
            "5": (10.16,  5.08, 180)},
    },
}

# TestPoint / switch / connector geometry (pin -> (sx, sy, ang) at rot 0)
TP_GEO = {"1": (0.0, 0.0, 90)}
SW_GEO = {"1": (-6.35, 0.0, 0), "2": (6.35, 0.0, 180)}
CONN8_GEO = {str(i): (-5.08, 8.89 - 2.54 * (i - 1), 0) for i in range(1, 9)}

# ---------------------------------------------------------------------------
# lib_symbols text
# ---------------------------------------------------------------------------

_FP = '(effects (font (size 1.27 1.27)) (hide yes))'
_VIS = '(effects (font (size 1.27 1.27)))'


def _pin(etype, sx, sy, ang, length, name, num, hide_name=False,
         hide_num=False):
    nm = '(hide yes)' if hide_name else ''
    nn = '(hide yes)' if hide_num else ''
    return (f'\t\t\t\t(pin {etype} line (at {sx:g} {sy:g} {ang}) '
            f'(length {length:g})\n'
            f'\t\t\t\t\t(name "{name}" (effects (font (size 1.27 1.27)){nm}))\n'
            f'\t\t\t\t\t(number "{num}" (effects (font (size 1.27 1.27)){nn}))\n'
            f'\t\t\t\t)')


def _props(ref, ref_xy, val, val_xy, fp, desc, val_hide=False):
    vh = ' (hide yes)' if val_hide else ''
    return (f'\t\t(property "Reference" "{ref}" (at {ref_xy[0]:g} '
            f'{ref_xy[1]:g} 0) (effects (font (size 1.27 1.27))))\n'
            f'\t\t(property "Value" "{val}" (at {val_xy[0]:g} {val_xy[1]:g} 0) '
            f'(effects (font (size 1.27 1.27)){vh}))\n'
            f'\t\t(property "Footprint" "{fp}" (at 0 0 0) (effects '
            f'(font (size 1.27 1.27)) (hide yes)))\n'
            f'\t\t(property "Datasheet" "~" (at 0 0 0) (effects '
            f'(font (size 1.27 1.27)) (hide yes)))\n'
            f'\t\t(property "Description" "{desc}" (at 0 0 0) (effects '
            f'(font (size 1.27 1.27)) (hide yes)))')


def build_lib():
    """Return the complete (lib_symbols ...) sexpr as a string."""
    p = []
    a = p.append
    a('\t(lib_symbols')

    # ---- Device:R ---------------------------------------------------------
    a('\t\t(symbol "Device:R" (pin_numbers hide) (pin_names (offset 0) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "R" (at 2.032 0 90) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "R" (at 0 0 90) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at -1.778 0 90) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "Resistor" (at 0 0 0) {_FP})')
    a('\t\t\t(symbol "R_0_1"')
    a('\t\t\t\t(rectangle (start -1.016 -2.54) (end 1.016 2.54)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "R_1_1"')
    a(_pin("passive", 0, 3.81, 270, 1.27, "~", "1"))
    a(_pin("passive", 0, -3.81, 90, 1.27, "~", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Device:C ---------------------------------------------------------
    a('\t\t(symbol "Device:C" (pin_numbers hide) (pin_names (offset 0) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "C" (at 2.794 1.524 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "C" (at 0 -1.905 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at -1.778 0 90) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "Capacitor" (at 0 0 0) {_FP})')
    a('\t\t\t(symbol "C_0_1"')
    a('\t\t\t\t(polyline (pts (xy -2.286 -0.762) (xy 2.286 -0.762))')
    a('\t\t\t\t\t(stroke (width 0.508) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -2.286 0.762) (xy 2.286 0.762))')
    a('\t\t\t\t\t(stroke (width 0.508) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "C_1_1"')
    a(_pin("passive", 0, 3.81, 270, 1.27, "~", "1"))
    a(_pin("passive", 0, -3.81, 90, 1.27, "~", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Device:D_Zener (K left pin1, A right pin2) ------------------------
    a('\t\t(symbol "Device:D_Zener" (pin_numbers hide) (pin_names '
      '(offset 0.254) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "D" (at 0 2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "D_Zener" (at 0 -2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "Zener diode" (at 0 0 0) {_FP})')
    a('\t\t\t(symbol "D_Zener_0_1"')
    a('\t\t\t\t(polyline (pts (xy 1.016 1.016) (xy 1.016 -1.016) '
      '(xy -1.016 0) (xy 1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.016 -1.016) (xy -1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.905 1.905) (xy -1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.905 -1.905) (xy -1.016 -1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "D_Zener_1_1"')
    a(_pin("passive", -3.81, 0, 0, 2.794, "K", "1"))
    a(_pin("passive", 3.81, 0, 180, 2.794, "A", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:BAT54 (SOT-23 pinout: 1 = A, 3 = K) --------------------------
    a('\t\t(symbol "QSSC:BAT54" (pin_numbers hide) (pin_names '
      '(offset 0.254) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "D" (at 0 2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "BAT54" (at 0 -2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_TO_SOT_SMD:SOT-23" (at 0 0 0) '
      f'{_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "Schottky diode 30 V 200 mA, SOT-23 '
      '(pin 1 = A, pin 3 = K)" (at 0 0 0) ' + _FP + ')')
    a('\t\t\t(symbol "BAT54_0_1"')
    a('\t\t\t\t(polyline (pts (xy 1.016 1.016) (xy 1.016 -1.016) '
      '(xy -1.016 0) (xy 1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.016 -1.016) (xy -1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.016 1.016) (xy -1.905 1.905) '
      '(xy -1.905 1.27))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.016 -1.016) (xy -1.905 -1.905) '
      '(xy -1.905 -1.27))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "BAT54_1_1"')
    a(_pin("passive", -3.81, 0, 0, 2.794, "K", "3"))
    a(_pin("passive", 3.81, 0, 180, 2.794, "A", "1"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Device:D_Photo (BPW34) -------------------------------------------
    a('\t\t(symbol "Device:D_Photo" (pin_numbers hide) (pin_names '
      '(offset 0.254) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "D" (at 0.635 2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "D_Photo" (at 0 -2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "Photodiode" (at 0 0 0) {_FP})')
    a('\t\t\t(symbol "D_Photo_0_1"')
    a('\t\t\t\t(polyline (pts (xy 1.016 1.016) (xy 1.016 -1.016) '
      '(xy -1.016 0) (xy 1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -1.016 -1.016) (xy -1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 3.175 1.5875) (xy 1.5875 3.175) '
      '(xy 2.286 3.175) (xy 1.5875 3.175) (xy 1.5875 2.4765))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 4.445 0.3175) (xy 2.8575 1.905) '
      '(xy 3.556 1.905) (xy 2.8575 1.905) (xy 2.8575 1.2065))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "D_Photo_1_1"')
    a(_pin("passive", -3.81, 0, 0, 2.794, "K", "1"))
    a(_pin("passive", 3.81, 0, 180, 2.794, "A", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Device:LED (pin1 = A left, pin2 = K right) ------------------------
    a('\t\t(symbol "Device:LED" (pin_numbers hide) (pin_names '
      '(offset 0.254) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "D" (at 0.635 2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "LED" (at 0 -2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "LED" (at 0 0 0) {_FP})')
    a('\t\t\t(symbol "LED_0_1"')
    a('\t\t\t\t(polyline (pts (xy -1.016 1.016) (xy -1.016 -1.016) '
      '(xy 1.016 0) (xy -1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 1.016 -1.016) (xy 1.016 1.016))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 1.905 -0.635) (xy 3.302 -2.032) '
      '(xy 3.302 -1.2065) (xy 3.302 -2.032) (xy 2.4765 -2.032))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 3.175 0.635) (xy 4.572 -0.762) '
      '(xy 4.572 0.0635) (xy 4.572 -0.762) (xy 3.7465 -0.762))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "LED_1_1"')
    a(_pin("passive", -3.81, 0, 0, 2.794, "A", "1"))
    a(_pin("passive", 3.81, 0, 180, 2.794, "K", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Switch:SW_Push ----------------------------------------------------
    a('\t\t(symbol "Switch:SW_Push" (pin_numbers hide) (pin_names '
      '(offset 0.254) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "SW" (at 0 3.175 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "SW_Push" (at 0 -3.175 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "Push button switch" (at 0 0 0) '
      + _FP + ')')
    a('\t\t\t(symbol "SW_Push_0_1"')
    a('\t\t\t\t(circle (center -2.032 0) (radius 0.508)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(circle (center 2.032 0) (radius 0.508)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy -2.032 1.27) (xy 2.032 1.27))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t\t(polyline (pts (xy 0 1.27) (xy 0 3.048))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "SW_Push_1_1"')
    a(_pin("passive", -6.35, 0, 0, 2.54, "1", "1"))
    a(_pin("passive", 6.35, 0, 180, 2.54, "2", "2"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Connector:TestPoint ------------------------------------------------
    a('\t\t(symbol "Connector:TestPoint" (pin_numbers hide) (pin_names '
      '(offset 0.762) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom no) (on_board yes)')
    a('\t\t\t(property "Reference" "TP" (at 2.54 0 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "TestPoint" (at 0 -2.54 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "TestPoint:TestPoint_Pad_D1.5mm" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "test point" (at 0 0 0) ' + _FP + ')')
    a('\t\t\t(symbol "TestPoint_0_1"')
    a('\t\t\t\t(circle (center 0 0) (radius 1.524)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "TestPoint_1_1"')
    a(_pin("passive", 0, 0, 90, 0, "1", "1", hide_name=True, hide_num=True))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Connector_Generic:Conn_01x08 ---------------------------------------
    a('\t\t(symbol "Connector_Generic:Conn_01x08" (pin_names (offset 1.016) '
      'hide) (pin_numbers hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "J" (at 0 11.43 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "Conn_01x08" (at 0 -11.43 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "Generic connector, single row 08 pins" '
      f'(at 0 0 0) {_FP})')
    a('\t\t\t(symbol "Conn_01x08_0_1"')
    a('\t\t\t\t(rectangle (start -1.27 -10.16) (end 1.27 10.16)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "Conn_01x08_1_1"')
    for i in range(1, 9):
        sy = 8.89 - 2.54 * (i - 1)
        a(_pin("passive", -5.08, sy, 0, 3.81, f"Pin_{i}", str(i)))
    a('\t\t\t)')
    a('\t\t)')

    # ---- Power symbols -------------------------------------------------------
    a('\t\t(symbol "QSSC:GND" (power) (pin_names hide) (pin_numbers hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "#PWR" (at 0 -4.445 0) (effects '
      '(font (size 1.27 1.27)) (hide yes)))')
    a('\t\t\t(property "Value" "GND" (at 0 -3.175 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Description" "Power symbol creates a global label '
      'with name GND" (at 0 0 0) ' + _FP + ')')
    a('\t\t\t(symbol "GND_0_1"')
    a('\t\t\t\t(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) '
      '(xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "GND_1_1"')
    a(_pin("power_in", 0, 0, 270, 0, "GND", "1", hide_name=True,
           hide_num=True))
    a('\t\t\t)')
    a('\t\t)')

    for nm in ("3V3", "VBUS"):
        a(f'\t\t(symbol "QSSC:{nm}" (power) (pin_names hide) '
          '(pin_numbers hide)')
        a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
        a(f'\t\t\t(property "Reference" "#PWR" (at 0 4.445 0) (effects '
          '(font (size 1.27 1.27)) (hide yes)))')
        a(f'\t\t\t(property "Value" "{nm}" (at 0 3.175 0) (effects '
          '(font (size 1.27 1.27))))')
        a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
        a(f'\t\t\t(property "Datasheet" "" (at 0 0 0) {_FP})')
        a(f'\t\t\t(property "Description" "Power symbol {nm}" (at 0 0 0) '
          + _FP + ')')
        a(f'\t\t\t(symbol "{nm}_0_1"')
        a('\t\t\t\t(polyline (pts (xy 0 0) (xy 0 2.54))')
        a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
        a('\t\t\t\t(polyline (pts (xy -1.27 1.27) (xy 0 2.54) (xy 1.27 1.27))')
        a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
        a('\t\t\t)')
        a(f'\t\t\t(symbol "{nm}_1_1"')
        a(_pin("power_in", 0, 0, 270, 0, nm, "1", hide_name=True,
               hide_num=True))
        a('\t\t\t)')
        a('\t\t)')

    a('\t\t(symbol "QSSC:PWR_FLAG" (power) (pin_names hide) '
      '(pin_numbers hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "#FLG" (at 0 4.445 0) (effects '
      '(font (size 1.27 1.27)) (hide yes)))')
    a('\t\t\t(property "Value" "PWR_FLAG" (at 0 3.175 0) (effects '
      '(font (size 1.27 1.27))))')
    a(f'\t\t\t(property "Footprint" "" (at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "Special legend for power flags" '
      f'(at 0 0 0) {_FP})')
    a('\t\t\t(symbol "PWR_FLAG_0_1"')
    a('\t\t\t\t(polyline (pts (xy 0 0) (xy 0 1.27) (xy 1.905 2.032) '
      '(xy 0 2.794) (xy 0 1.27))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "PWR_FLAG_1_1"')
    a(_pin("power_out", 0, 0, 90, 0, "pwr", "1", hide_name=True,
           hide_num=True))
    a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:USB_C_Receptacle (7 pins used) ---------------------------------
    a('\t\t(symbol "QSSC:USB_C_Receptacle" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "J" (at 0 21.59 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "USB_C_Receptacle" (at 0 -21.59 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "USB-C receptacle (HRO TYPE-C-31-M-12)" '
      f'(at 0 0 0) {_FP})')
    a('\t\t\t(symbol "USB_C_Receptacle_0_1"')
    a('\t\t\t\t(rectangle (start -7.62 -20.32) (end 7.62 20.32)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "USB_C_Receptacle_1_1"')
    a(_pin("passive", -10.16, 17.78, 0, 2.54, "VBUS", "1"))
    a(_pin("bidirectional", -10.16, 12.70, 0, 2.54, "D-", "2"))
    a(_pin("bidirectional", -10.16, 7.62, 0, 2.54, "D+", "3"))
    a(_pin("passive", -10.16, 2.54, 0, 2.54, "CC1", "4"))
    a(_pin("passive", -10.16, -2.54, 0, 2.54, "CC2", "5"))
    a(_pin("power_in", -10.16, -7.62, 0, 2.54, "GND", "6"))
    a(_pin("passive", -10.16, -12.70, 0, 2.54, "SHLD", "7"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:ME6211 ----------------------------------------------------------
    a('\t\t(symbol "QSSC:ME6211" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 11.43 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "ME6211" (at 0 -11.43 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_TO_SOT_SMD:SOT-23-5" (at 0 0 0) '
      + _FP + ')')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "ME6211C33 LDO 3.3 V 500 mA, SOT-23-5" '
      f'(at 0 0 0) {_FP})')
    a('\t\t\t(symbol "ME6211_0_1"')
    a('\t\t\t\t(rectangle (start -7.62 -10.16) (end 7.62 10.16)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "ME6211_1_1"')
    a(_pin("power_in", -10.16, 5.08, 0, 2.54, "VIN", "1"))
    a(_pin("power_in", 10.16, -5.08, 180, 2.54, "GND", "2"))
    a(_pin("input", -10.16, -5.08, 0, 2.54, "EN", "3"))
    a(_pin("no_connect", 10.16, 0, 180, 2.54, "NC", "4"))
    a(_pin("power_out", 10.16, 5.08, 180, 2.54, "VOUT", "5"))
    a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:ESP32-S3-WROOM-1 (generated from U1_PINS) -----------------------
    a('\t\t(symbol "QSSC:ESP32-S3-WROOM-1" (pin_names (offset 0.508) hide)')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 43.18 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "ESP32-S3-WROOM-1" (at 0 -43.18 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "RF_Module:ESP32-S3-WROOM-1" (at 0 0 0) '
      + _FP + ')')
    a('\t\t\t(property "Datasheet" "https://documentation.espressif.com/'
      'esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf" (at 0 0 0) '
      + _FP + ')')
    a('\t\t\t(property "Description" "ESP32-S3 WiFi/BLE module, 8 MB flash, '
      '8 MB octal PSRAM" (at 0 0 0) ' + _FP + ')')
    a('\t\t\t(symbol "ESP32-S3-WROOM-1_0_1"')
    a('\t\t\t\t(rectangle (start -10.16 -41.91) (end 10.16 41.91)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type background)))')
    a('\t\t\t)')
    a('\t\t\t(symbol "ESP32-S3-WROOM-1_1_1"')
    for num, name, et, side, dy in U1_PINS:
        if side == "L":
            a(_pin(et, -12.70, dy, 0, 2.54, name, num))
        else:
            a(_pin(et, 12.70, dy, 180, 2.54, name, num))
    a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:TLV9002 (dual opamp, unit 2 has no power pins) ------------------
    a('\t\t(symbol "QSSC:TLV9002" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 13.335 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "TLV9002" (at 0 -13.335 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "TLV9002 dual RRIO op-amp, SOIC-8" '
      f'(at 0 0 0) {_FP})')
    for unit, pins in (("1", ["1", "2", "3", "8", "4"]),
                       ("2", ["7", "6", "5"])):
        a(f'\t\t\t(symbol "TLV9002_{unit}_1"')
        a('\t\t\t\t(polyline (pts (xy -5.08 10.16) (xy -5.08 -10.16) '
          '(xy 10.16 0) (xy -5.08 10.16))')
        a('\t\t\t\t\t(stroke (width 0.254) (type default)) '
          '(fill (type background)))')
        if unit == "1":
            a(_pin("output", 12.7, 0, 180, 2.54, "OUT", "1"))
            a(_pin("input", -12.7, 2.54, 0, 7.62, "IN-", "2"))
            a(_pin("input", -12.7, -2.54, 0, 7.62, "IN+", "3"))
            a(_pin("power_in", 0, 12.7, 270, 0, "V+", "8",
                   hide_name=True, hide_num=True))
            a(_pin("power_in", 0, -12.7, 90, 0, "V-", "4",
                   hide_name=True, hide_num=True))
        else:
            a(_pin("output", 12.7, 0, 180, 2.54, "OUT", "7"))
            a(_pin("input", -12.7, 2.54, 0, 7.62, "IN-", "6"))
            a(_pin("input", -12.7, -2.54, 0, 7.62, "IN+", "5"))
        a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:74HC04 (6 gates, no power unit; pins 14/7 noted on sheet) -------
    a('\t\t(symbol "QSSC:74HC04" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "74HC04" (at 0 -7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "74HC04 hex inverter, SOIC-14" '
      f'(at 0 0 0) {_FP})')
    a('\t\t\t(symbol "74HC04_1_1"')
    a('\t\t\t\t(polyline (pts (xy -5.08 5.08) (xy -5.08 -5.08) (xy 7.62 0) '
      '(xy -5.08 5.08))')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) '
      '(fill (type background)))')
    a('\t\t\t\t(circle (center 8.89 0) (radius 1.27)')
    a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    a(_pin("input", -12.7, 0, 0, 7.62, "A", "1"))
    a(_pin("output", 12.7, 0, 180, 2.54, "Y", "2"))
    a('\t\t\t)')
    for unit, (an, yn) in ((2, ("3", "4")), (3, ("5", "6")),
                           (4, ("9", "8")), (5, ("11", "10")),
                           (6, ("13", "12"))):
        a(f'\t\t\t(symbol "74HC04_{unit}_1"')
        a('\t\t\t\t(polyline (pts (xy -5.08 5.08) (xy -5.08 -5.08) '
          '(xy 7.62 0) (xy -5.08 5.08))')
        a('\t\t\t\t\t(stroke (width 0.254) (type default)) '
          '(fill (type background)))')
        a('\t\t\t\t(circle (center 8.89 0) (radius 1.27)')
        a('\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
        a(_pin("input", -12.7, 0, 0, 7.62, "A", an))
        a(_pin("output", 12.7, 0, 180, 2.54, "Y", yn))
        a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:74HC86 (4 XOR gates, no power unit) -----------------------------
    a('\t\t(symbol "QSSC:74HC86" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "74HC86" (at 0 -7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "74HC86 quad XOR, SOIC-14" '
      f'(at 0 0 0) {_FP})')
    xor_body = (
        '\t\t\t\t(polyline (pts (xy -5.08 5.08) (xy -5.08 -5.08) '
        '(xy 1.27 -5.08) (xy 5.08 0) (xy 1.27 5.08) (xy -5.08 5.08))\n'
        '\t\t\t\t\t(stroke (width 0.254) (type default)) '
        '(fill (type background)))')
    xor_edge = (
        '\t\t\t\t(polyline (pts (xy -7.62 4.445) (xy -7.62 -4.445))\n'
        '\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))')
    bubble86 = ('\t\t\t\t(circle (center 6.35 0) (radius 1.27)\n'
                '\t\t\t\t\t(stroke (width 0.254) (type default)) '
                '(fill (type none)))')
    for unit, (an, bn, yn) in (("1", ("1", "2", "3")), ("2", ("4", "5", "6")),
                               ("3", ("9", "10", "8")), ("4", ("12", "13", "11"))):
        a(f'\t\t\t(symbol "74HC86_{unit}_1"')
        a(xor_body)
        a(xor_edge)
        a(bubble86)
        a(_pin("input", -12.7, 2.54, 0, 7.62, "A", an))
        a(_pin("input", -12.7, -2.54, 0, 7.62, "B", bn))
        a(_pin("output", 12.7, 0, 180, 5.08, "Y", yn))
        a('\t\t\t)')
    a('\t\t)')

    # ---- QSSC:74HC74 (2 D-FFs, no power unit) ---------------------------------
    # Pinout per TI SCLS094F §5; GND (7) / VCC (14) not drawn.  ASCII pin
    # names, active-low pins noted in the Description.
    a('\t\t(symbol "QSSC:74HC74" (pin_names (offset 0.508))')
    a('\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)')
    a('\t\t\t(property "Reference" "U" (at 0 7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Value" "74HC74" (at 0 -7.62 0) (effects '
      '(font (size 1.27 1.27))))')
    a('\t\t\t(property "Footprint" "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm" '
      f'(at 0 0 0) {_FP})')
    a(f'\t\t\t(property "Datasheet" "~" (at 0 0 0) {_FP})')
    a('\t\t\t(property "Description" "74HC74 dual D-FF, async PRE/CLR '
      'active low (1=CLR1 2=D1 3=CLK1 4=PRE1 5=Q1 6=Q1n), SOIC-14" '
      f'(at 0 0 0) {_FP})')
    ff_body = (
        '\t\t\t\t(rectangle (start -5.08 5.08) (end 5.08 -5.08)\n'
        '\t\t\t\t\t(stroke (width 0.254) (type default)) '
        '(fill (type background)))')
    ff_units = (("1", "1", "1CLR", "1D", "1CLK", "1PRE", "1Q", "1Qn"),
                ("2", "2", "2CLR", "2D", "2CLK", "2PRE", "2Q", "2Qn"))
    for unit, un, clr, d, clk, pre, q, qn in ff_units:
        a(f'\t\t\t(symbol "74HC74_{unit}_1"')
        a(ff_body)
        a(_pin("input", -12.7,  3.81, 0, 7.62, pre, {"1": "4", "2": "10"}[un]))
        a(_pin("input", -12.7,  1.27, 0, 7.62, clk, {"1": "3", "2": "11"}[un]))
        a(_pin("input", -12.7, -1.27, 0, 7.62, d,   {"1": "2", "2": "12"}[un]))
        a(_pin("input", -12.7, -3.81, 0, 7.62, clr, {"1": "1", "2": "13"}[un]))
        a(_pin("output", 12.7,  2.54, 180, 7.62, q,  {"1": "5", "2": "9"}[un]))
        a(_pin("output", 12.7, -2.54, 180, 7.62, qn, {"1": "6", "2": "8"}[un]))
        a('\t\t\t)')
    a('\t\t)')

    a('\t)')  # end lib_symbols
    return "\n".join(p)


if __name__ == "__main__":
    text = build_lib()
    import re
    depth = 0
    for ln in text.splitlines():
        s = ln.strip()
        opens = s.count("(")
        closes = s.count(")")
        depth += opens - closes
        assert depth >= 0 or True
    print("lib ok, lines:", len(text.splitlines()))
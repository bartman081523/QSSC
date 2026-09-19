# -*- coding: utf-8 -*-
"""eco_zone_s1.py — S1 ring-oscillator + XOR chain, SOIC decoupling, charge
pump for gen_eco_sch.py."""

from eco_emit import C, DIO, R, TP, ic_unit, register_ic

GND = ("L", "GND")          # grounded unused-gate inputs join GND by name


def s1_zone():
    out = []
    a = out.append
    # ---- U5 74HC04: 3-inverter ring (RING_A) + spare gates ----------------
    a(ic_unit("QSSC:74HC04", "U5", 1, 237.49, 40.64,
              {"1": ("L", "RING_A"), "2": ("L", "R1A")},
              ref_xy=(237.49, 34.29), val_xy=(237.49, 47.625)))
    a(ic_unit("QSSC:74HC04", "U5", 2, 237.49, 52.07,
              {"3": ("L", "R1A"), "4": ("L", "R1B")},
              ref_xy=(237.49, 45.72), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U5", 3, 237.49, 63.5,
              {"5": ("L", "R1B"), "6": ("L", "RING_A")},
              ref_xy=(237.49, 57.15), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U5", 4, 237.49, 99.06,
              {"9": ("L", "RING_B"), "8": ("L", "PUMP_CLK")},
              ref_xy=(237.49, 92.71), hide_value=True))
    # unused inverters: input to GND, output no-connect
    a(ic_unit("QSSC:74HC04", "U5", 5, 273.05, 96.52,
              {"11": GND, "10": ("N",)},
              ref_xy=(273.05, 90.17), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U5", 6, 273.05, 110.49,
              {"13": GND, "12": ("N",)},
              ref_xy=(273.05, 104.14), hide_value=True))
    # ---- U6 74HC04: 5-inverter ring (RING_B) ------------------------------
    a(ic_unit("QSSC:74HC04", "U6", 1, 302.26, 40.64,
              {"1": ("L", "RING_B"), "2": ("L", "R2A")},
              ref_xy=(302.26, 34.29), val_xy=(302.26, 47.625)))
    a(ic_unit("QSSC:74HC04", "U6", 2, 302.26, 52.07,
              {"3": ("L", "R2A"), "4": ("L", "R2B")},
              ref_xy=(302.26, 45.72), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U6", 3, 302.26, 63.5,
              {"5": ("L", "R2B"), "6": ("L", "R2C")},
              ref_xy=(302.26, 57.15), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U6", 4, 302.26, 74.93,
              {"9": ("L", "R2C"), "8": ("L", "R2D")},
              ref_xy=(302.26, 68.58), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U6", 5, 302.26, 86.36,
              {"11": ("L", "R2D"), "10": ("L", "RING_B")},
              ref_xy=(302.26, 80.01), hide_value=True))
    a(ic_unit("QSSC:74HC04", "U6", 6, 273.05, 69.85,
              {"13": GND, "12": ("N",)},
              ref_xy=(273.05, 63.5), hide_value=True))
    # ---- U7 74HC86: XOR + grounded spare gates ----------------------------
    a(ic_unit("QSSC:74HC86", "U7", 1, 342.9, 46.99,
              {"1": ("L", "RING_A"), "2": ("L", "RING_B"),
               "3": ("L", "S1_XOR")},
              ref_xy=(342.9, 40.64), val_xy=(342.9, 53.34)))
    a(ic_unit("QSSC:74HC86", "U7", 2, 342.9, 63.5,
              {"4": GND, "5": GND, "6": ("N",)},
              ref_xy=(342.9, 57.15), hide_value=True))
    a(ic_unit("QSSC:74HC86", "U7", 3, 342.9, 80.01,
              {"9": GND, "10": GND, "8": ("N",)},
              ref_xy=(342.9, 73.66), hide_value=True))
    a(ic_unit("QSSC:74HC86", "U7", 4, 342.9, 96.52,
              {"12": GND, "13": GND, "11": ("N",)},
              ref_xy=(342.9, 90.17), hide_value=True))
    register_ic("U5", "QSSC:74HC04", "74HC04")
    register_ic("U6", "QSSC:74HC04", "74HC04")
    register_ic("U7", "QSSC:74HC86", "74HC86")
    # ---- SOIC-14 decoupling (power pins 14/7 not drawn) --------------------
    a(C("C5", "100n", 227.33, 116.84, ("P", "3V3"), ("P", "GND")))
    a(C("C6", "100n", 234.95, 116.84, ("P", "3V3"), ("P", "GND")))
    a(C("C7", "100n", 242.57, 116.84, ("P", "3V3"), ("P", "GND")))
    a(C("C16", "10u", 250.19, 116.84, ("P", "3V3"), ("P", "GND")))
    # ---- test points -------------------------------------------------------
    a(TP("TP4", "PUMP_CLK", 222.25, 90.17, "up"))
    a(TP("TP5", "3V3", 222.25, 78.74, "up"))
    return "".join(out)


def pump_zone():
    """Rail-clamped charge pump: PUMP_CLK -C17- M1; D3 clamps M1 trough to
    3V3 (A=pin1 top, K=pin3 bottom, rot 90); D2 rectifies to VPUMP."""
    out = []
    a = out.append
    bat54_fp = "Package_TO_SOT_SMD:SOT-23"
    bat54_desc = "BAT54 Schottky (1=A, 3=K)"
    a(C("C17", "100n", 264.16, 113.03, ("L", "PUMP_CLK"), ("L", "M1")))
    a(DIO("D3", "QSSC:BAT54", "BAT54", bat54_fp, bat54_desc,
          264.16, 135.89, "1", "3", ("P", "3V3"), ("L", "M1"), rot=90))
    a(DIO("D2", "QSSC:BAT54", "BAT54", bat54_fp, bat54_desc,
          275.59, 124.46, "3", "1", ("L", "VPUMP"), ("L", "M1")))
    a(C("C19", "10u", 287.02, 124.46, ("L", "VPUMP"), ("P", "GND")))
    a(C("C18", "100n", 297.18, 124.46, ("L", "VPUMP"), ("P", "GND")))
    a(R("R8", "1k", 307.34, 124.46, ("L", "VPUMP"), ("L", "ZN")))
    a(DIO("D1", "Device:D_Zener", "BZX55C5V1",
          "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal",
          "Zener 5.1 V (DO-35)", 307.34, 140.97, "1", "2",
          ("L", "ZN"), ("P", "GND")))
    a(TP("TP6", "VPUMP", 317.5, 120.65, "up"))
    return "".join(out)
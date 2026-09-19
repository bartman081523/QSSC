# -*- coding: utf-8 -*-
"""eco_zone_dff.py — F2 decision: 74HC74 race-window sampler (U8) for
gen_eco_sch.py.

V2 cross-engine basis (iverilog sim_dff.py v2, commit 84baa8a, 5/5 PASS):
RING_A -> D, RING_B -> CLK, race window aperture, Q carries the race bit
(h ~ 0.97 bit/race, 6.07e6 races/s at AP = 11 ns).  The PCNT gate-LSB
path adds nothing over the plain XOR chain (97 bit/s); the deliverable
path is a direct q bit-stream readout on DFF_Q.  FF2 tied off (PRE/CLR
high, D/CLK low, outputs NC).  Tap loads: +1 HC-input per ring, inside
the 5-12.5 MHz band validated by the pump cross-engine sweep.
"""

from eco_emit import C, TP, ic_unit, register_ic

GND = ("L", "GND")          # grounded unused-FF inputs join GND by name

DFF_X = 374.65              # S1 DFF zone, right of U7 (sheet x 355..415)
FF1_Y = 50.8
FF2_Y = 68.58


def dff_zone():
    out = []
    a = out.append
    # ---- U8.1 FF1: the race-window sampler --------------------------------
    # Pinout per TI SCLS094F §5 (14-pin D/DB/N/NS/PW/J/W): 1=1CLRbar, 2=1D,
    # 3=1CLK, 4=1PREbar, 5=1Q, 6=1Qbar (GND 7, VCC 14 not drawn, like U5-U7).
    a(ic_unit("QSSC:74HC74", "U8", 1, DFF_X, FF1_Y,
              {"1": ("P", "3V3"),          # 1CLRbar (async, active low)
               "2": ("L", "RING_A"),       # 1D
               "3": ("L", "RING_B"),       # 1CLK
               "4": ("P", "3V3"),          # 1PREbar (async, active low)
               "5": ("L", "DFF_Q"),        # 1Q -> IO21 (direct q readout)
               "6": ("N",)},               # 1Qbar unused
              ref_xy=(DFF_X, FF1_Y - 6.35), val_xy=(DFF_X, FF1_Y + 6.35)))
    # ---- U8.2 FF2: tied off (no clock source; must not float) -------------
    a(ic_unit("QSSC:74HC74", "U8", 2, DFF_X, FF2_Y,
              {"8": ("N",),                # 2Qbar
               "9": ("N",),                # 2Q
               "10": ("P", "3V3"),         # 2PREbar
               "11": GND,                  # 2CLK
               "12": GND,                  # 2D
               "13": ("P", "3V3")},        # 2CLRbar
              ref_xy=(DFF_X, FF2_Y - 6.35), hide_value=True))
    register_ic("U8", "QSSC:74HC74", "74HC74")
    # ---- SOIC-14 decoupling (power pins 14/7 not drawn) --------------------
    a(C("C21", "100n", 351.79, 62.23, ("P", "3V3"), ("P", "GND")))
    # ---- test point ---------------------------------------------------------
    a(TP("TP7", "DFF_Q", 397.51, 48.26, "up"))
    return "".join(out)
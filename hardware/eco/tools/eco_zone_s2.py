# -*- coding: utf-8 -*-
"""eco_zone_s2.py — S2 zener-avalanche channel and VREF buffer (U3
TLV9002) for gen_eco_sch.py."""

from eco_emit import C, R, TP, ic_unit, register_ic


def s2_zone():
    out = []
    a = out.append
    # C10 AC-couples the ZN bias into S2IN; R11 1M biases S2IN to VREF
    a(C("C10", "100n", 30.48, 181.61, ("L", "ZN"), ("L", "S2IN")))
    a(R("R11", "1M", 41.91, 181.61, ("L", "S2IN"), ("L", "VREF"),
        ))
    # U3.1 inverting stage: gain approx -100 (R9 100k / R10 1k)
    a(R("R9", "100k", 46.99, 167.64, ("L", "S2FB"), ("L", "S2AMP"),
        ))
    a(R("R10", "1k", 54.61, 167.64, ("L", "S2FB"), ("L", "VREF"),
        ))
    a(ic_unit("QSSC:TLV9002", "U3", 1, 69.85, 179.07,
              {"2": ("L", "S2FB"), "3": ("L", "S2IN"),
               "1": ("L", "S2AMP"), "8": ("P", "3V3"), "4": ("P", "GND")},
              ref_xy=(69.85, 166.37), val_xy=(69.85, 190.5)))
    # output: R16 1k + C13 10n low-pass into ADC_S2 (IO1)
    a(R("R16", "1k", 91.44, 179.07, ("L", "S2AMP"), ("L", "ADC_S2"),
        ))
    a(C("C13", "10n", 99.06, 179.07, ("L", "ADC_S2"), ("P", "GND")))
    a(TP("TP1", "S2AMP", 107.95, 179.07, "down"))
    # U3.1 VCC decoupling
    a(C("C8", "100n", 46.99, 196.85, ("P", "3V3"), ("P", "GND")))
    # VREF divider: R23/R24 10k each, U3.2 buffers to VREFB
    a(R("R23", "10k", 78.74, 200.66, ("P", "3V3"), ("L", "VREFD"),
        ))
    a(R("R24", "10k", 78.74, 213.36, ("W", "VREFD"), ("P", "GND")))
    a(ic_unit("QSSC:TLV9002", "U3", 2, 69.85, 209.55,
              {"6": ("L", "VREFB"), "5": ("L", "VREFD"),
               "7": ("L", "VREFB")},
              ref_xy=(69.85, 203.2), val_xy=(69.85, 215.9),
              hide_value=True))
    # R25 100R + C20 10u decouple VREF
    a(R("R25", "100R", 93.98, 207.01, ("L", "VREFB"), ("L", "VREF"),
        ))
    a(C("C20", "10u", 102.87, 207.01, ("L", "VREF"), ("P", "GND")))
    a(TP("TP3", "VREF", 111.76, 207.01, "down"))
    register_ic("U3", "QSSC:TLV9002", "TLV9002")
    return "".join(out)
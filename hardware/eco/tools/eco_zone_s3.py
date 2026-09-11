# -*- coding: utf-8 -*-
"""eco_zone_s3.py — S3 shot-noise photodiode channel (G4) and 1x08 pin
headers for gen_eco_sch.py."""

from eco_emit import (C, DIO, LED, R, TP, ic_unit, label, register_ic,
                      _register, _net, _symbol_instance, wire)

HDR_FP = "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical"


def s3_zone():
    out = []
    a = out.append
    # D4 BPW34 reverse-biased: K (pin1) to TIA_IN, A (pin2) to GND.
    # FP: BPW34 is an Osram DIL-2 photodiode, 5.08 mm lead pitch
    # (Vishay datasheet 5.4x4.3 mm body; LCSC C85128 P=5.1 mm) ->
    # official OptoDevice DIL2 4.3x4.65mm_P5.08mm.
    a(DIO("D4", "Device:D_Photo", "BPW34",
          "OptoDevice:Osram_DIL2_4.3x4.65mm_P5.08mm",
          "Photodiode BPW34", 133.35, 168.91, "1", "2",
          ("L", "TIA_IN"), ("P", "GND")))
    # TIA: U4.1, R12 470k || C11 4.7p
    a(ic_unit("QSSC:TLV9002", "U4", 1, 162.56, 168.91,
              {"2": ("L", "TIA_IN"), "3": ("L", "VREF"),
               "1": ("L", "S3TIA"), "8": ("P", "3V3"), "4": ("P", "GND")},
              ref_xy=(172.72, 162.56), val_xy=(170.18, 176.53)))
    a(R("R12", "470k", 140.97, 191.77, ("L", "TIA_IN"), ("L", "S3TIA")))
    a(C("C11", "4.7p", 148.59, 191.77, ("L", "TIA_IN"), ("L", "S3TIA")))
    # second stage: gain approx -100 (R14 1M / R13 10k), AC-coupled;
    # R14 1M (sim finding F1: x24 was below the ADC noise floor)
    a(C("C12", "100n", 191.77, 168.91, ("L", "S3TIA"), ("L", "S3IN2")))
    a(R("R15", "1M", 201.93, 175.26, ("L", "S3IN2"), ("L", "VREF")))
    a(ic_unit("QSSC:TLV9002", "U4", 2, 162.56, 207.01,
              {"6": ("L", "S3FB"), "5": ("L", "S3IN2"),
               "7": ("L", "S3OUT")},
              ref_xy=(162.56, 200.66), val_xy=(162.56, 219.71),
              hide_value=True))
    a(R("R13", "10k", 132.08, 200.66, ("L", "S3FB"), ("L", "VREF")))
    a(R("R14", "1M", 139.7, 200.66, ("L", "S3FB"), ("L", "S3OUT")))
    # output: R17 1k + C14 10n low-pass into ADC_S3 (IO2)
    a(R("R17", "1k", 186.69, 203.2, ("L", "S3OUT"), ("L", "ADC_S3")))
    a(C("C14", "10n", 195.58, 203.2, ("L", "ADC_S3"), ("P", "GND")))
    a(TP("TP2", "S3TIA", 204.47, 160.02, "down"))
    # illuminator: IO5 -> R18 330R -> D5 -> GND
    a(R("R18", "330R", 209.55, 191.77, ("L", "LED_A"), ("L", "LED_S3")))
    a(LED("D5", "LED", 209.55, 204.47, ("W", "LED_S3"), ("P", "GND")))
    register_ic("U4", "QSSC:TLV9002", "TLV9002")
    return "".join(out)


def conn8(ref, value, x, y, atts):
    """1x08 pin header; all 8 pins as local labels (power nets included)."""
    out = []
    a = out.append
    for i, att in enumerate(atts, start=1):
        py = y - 8.89 + 2.54 * (i - 1)
        ex = x - 5.08 - 2.54
        a(wire(x - 5.08, py, ex, py))
        a(label(att, ex, py))
        _net(att, f"{ref}.{i}")
    a(_symbol_instance(
        "Connector_Generic:Conn_01x08", ref, value, x, y, 0, 1,
        [str(i) for i in range(1, 9)], HDR_FP,
        "Pin header 1x08, 2.54 mm", True,
        ref_xy=(x + 2.54, y - 11.43), val_xy=(x, y + 11.43)))
    _register(ref, value, HDR_FP, "Pin header 1x08, 2.54 mm", True)
    return "".join(out)


def headers_zone():
    out = []
    a = out.append
    a(conn8("J2", "GPIO_HDR", 262.89, 170.18,
            ["3V3", "GND", "TXD0", "RXD0", "EN", "BOOT", "VBUS", "GND"]))
    a(conn8("J3", "ANALOG_HDR", 297.18, 170.18,
            ["3V3", "GND", "VREF", "ADC_S2", "ADC_S3", "S1_XOR",
             "RING_A", "RING_B"]))
    return "".join(out)
# -*- coding: utf-8 -*-
"""eco_zone_mcu.py — MCU support: reset/straps, boot button, status LED,
module decoupling caps for gen_eco_sch.py."""

from eco_emit import C, DIO, LED, R, SW

RESET_FP = "Button_Switch_THT:SW_PUSH_6mm"


def mcu_zone():
    out = []
    a = out.append
    # EN: pull-up R1, reset cap C15, reset button SW2
    a(R("R1", "10k", 123.19, 90.17, ("P", "3V3"), ("L", "EN")))
    a(C("C15", "1u", 130.81, 92.71, ("L", "EN"), ("P", "GND")))
    a(SW("SW2", "RESET", 107.95, 96.52, ("L", "EN"), ("P", "GND")))
    # straps: IO3 pull-up, IO46 pull-down
    a(R("R3", "10k", 123.19, 128.27, ("P", "3V3"), ("L", "IO3")))
    a(R("R5", "10k", 130.81, 138.43, ("L", "IO46"), ("P", "GND")))
    # boot: BOOT pull-up R2, IO45 pull-down R4, boot button SW1
    a(R("R2", "10k", 182.88, 134.62, ("P", "3V3"), ("L", "BOOT")))
    a(R("R4", "10k", 190.5, 138.43, ("L", "IO45"), ("P", "GND")))
    a(SW("SW1", "BOOT", 196.85, 163.83, ("L", "BOOT"), ("P", "GND")))
    # status LED: IO47 -> R20 1k -> D7 -> GND
    a(R("R20", "1k", 182.88, 152.4, ("L", "ST_LED"), ("L", "STLED_A")))
    a(DIO("D7", "Device:LED", "LED", "LED_SMD:LED_0805_2012Metric",
          "LED 0805", 182.88, 165.1, "1", "2", ("W", "STLED_A"),
          ("P", "GND"), ref_xy=(176.53, 166.37)))
    # module decoupling
    a(C("C3", "100n", 170.18, 80.01, ("P", "3V3"), ("P", "GND")))
    a(C("C4", "10u", 180.34, 80.01, ("P", "3V3"), ("P", "GND")))
    a(C("C9", "100n", 172.72, 106.68, ("P", "3V3"), ("P", "GND")))
    return "".join(out)
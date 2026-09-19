# -*- coding: utf-8 -*-
"""eco_zone_power.py — USB-C input, CC pull-downs, USB series resistors,
ME6211 LDO, bulk caps and power LED for gen_eco_sch.py."""

from eco_emit import (C, DIO, LED, R, label, nc, pwr_flag, rail,
                      register_ic, _net, _STUB, _symbol_instance, wire)

USB_FP = "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12"
USB_DESC = "USB-C receptacle, HRO TYPE-C-31-M-12"

# J1 pin -> attachment (top to bottom, symbol pins 1..7 at x -10.16,
# sy 17.78 .. -12.70)
J1_ATTS = [("P", "VBUS"), ("L", "USBDM"), ("L", "USBDP"), ("L", "CC1"),
           ("L", "CC2"), ("P", "GND"), ("P", "GND")]

J1_X, J1_Y = 30.48, 69.85
STUB = 2.54


def usb_c():
    """J1 USB-C receptacle, 7 pins, pins on the left side."""
    out = []
    a = out.append
    for i, att in enumerate(J1_ATTS, start=1):
        py = J1_Y - 17.78 + 5.08 * (i - 1)
        ex = J1_X - 10.16 - STUB          # 17.78
        where = f"J1.{i}"
        if att[0] == "P":
            a(wire(J1_X - 10.16, py, ex, py))
            a(rail(att[1], ex, py))
            _net(att[1], where)
        else:  # "L"
            a(wire(J1_X - 10.16, py, ex, py))
            a(label(att[1], ex, py))
            _net(att[1], where)
    a(_symbol_instance(
        "QSSC:USB_C_Receptacle", "J1", "USB_C_Receptacle",
        J1_X, J1_Y, 0, 1, {str(i) for i in range(1, 8)}, USB_FP, USB_DESC,
        True, ref_xy=(34.29, 46.99), val_xy=(30.48, 92.71)))
    from eco_emit import _register
    _register("J1", "USB_C_Receptacle", USB_FP, USB_DESC, True)
    return "".join(out)


def power_zone():
    """CC pull-downs, USB series Rs, LDO, caps, power LED."""
    out = []
    a = out.append
    a(usb_c())
    a(R("R21", "5.1k", 43.18, 67.31, ("L", "CC1"), ("P", "GND")))
    a(R("R22", "5.1k", 53.34, 67.31, ("L", "CC2"), ("P", "GND")))
    a(R("R6", "22R", 77.47, 59.69, ("L", "USBDM"), ("L", "USBDM2")))
    a(R("R7", "22R", 87.63, 59.69, ("L", "USBDP"), ("L", "USBDP2")))
    # C1 VBUS/GND bulk + PWR_FLAGs (ERC drives both nets)
    a(C("C1", "10u", 45.72, 43.18, ("P", "VBUS"), ("P", "GND")))
    a(wire(45.72, 36.83, 50.8, 36.83))
    a(pwr_flag(50.8, 36.83, "VBUS"))
    a(wire(45.72, 49.53, 50.8, 49.53))
    a(pwr_flag(50.8, 49.53, "GND"))
    a(R("R19", "1k", 107.95, 43.18, ("P", "3V3"), ("L", "PWRLED")))
    a(LED("D6", "LED", 107.95, 55.88, ("W", "PWRLED"), ("P", "GND")))
    return "".join(out)


def ldo_zone():
    """U2 ME6211 LDO + 3V3 bulk cap C2."""
    out = []
    a = out.append
    a(_ldo_u2())
    a(C("C2", "10u", 96.52, 43.18, ("P", "3V3"), ("P", "GND")))
    return "".join(out)


def _ldo_u2():
    """ME6211C33: 1=VIN (VBUS), 3=EN (VBUS), 5=VOUT (3V3, power_out),"""
    """2=GND, 4=NC."""
    out = []
    a = out.append
    # 2.54 above the R6/R7 label rows (y 53.34 / 66.04): U2.2's GND stub
    # wire must not pass through the USBDM label point (77.47, 53.34).
    x, y = 66.04, 45.72
    s = 2.54
    geo = {"1": (-10.16, 5.08, 0), "2": (10.16, -5.08, 180),
           "3": (-10.16, -5.08, 0), "4": (10.16, 0, 180),
           "5": (10.16, 5.08, 180)}
    att = {"1": ("P", "VBUS"), "3": ("L", "VBUS"), "5": ("P", "3V3"),
           "2": ("P", "GND"), "4": ("N",)}
    for pin, (sx, sy, ang) in geo.items():
        px, py = x + sx, y - sy
        dx, dy = _STUB[ang]
        spec = att[pin]
        if spec[0] == "P":
            a(wire(px, py, px + dx * s, py + dy * s))
            a(rail(spec[1], px + dx * s, py + dy * s))
            _net(spec[1], f"U2.{pin}")
        elif spec[0] == "N":
            a(nc(px, py))
        else:  # "L"
            a(wire(px, py, px + dx * s, py + dy * s))
            a(label(spec[1], px + dx * s, py + dy * s))
            _net(spec[1], f"U2.{pin}")
    a(_symbol_instance(
        "QSSC:ME6211", "U2", "ME6211C33", x, y, 0, 1, set(geo), None, None,
        True, ref_xy=(66.04, 34.29), val_xy=(66.04, 59.69)))
    register_ic("U2", "QSSC:ME6211", "ME6211C33")
    return "".join(out)
# -*- coding: utf-8 -*-
"""eco_u1.py — U1 ESP32-S3-WROOM-1 placement for gen_eco_sch.py."""

from eco_emit import label, nc, rail, register_ic, wire, _net, _STUB, \
    _symbol_instance
from eco_lib import U1_PINS

# U1 anchor
U1_X, U1_Y = 153.67, 130.81

# pin -> attachment spec.  "P" = rail AT connection point, "L" = label at
# stub end (wire 2.54), "N" = no-connect at connection point, "PR" = stub +
# rail at stub end (pin 1 GND, keeps the rail off the symbol outline).
U1_ATT = {
    "2":  ("P", "3V3"),        # 3V3 supply (left top)
    "3":  ("L", "EN"),         # reset (RC + button)
    "4":  ("L", "S1_XOR"),     # PCNT input
    "5":  ("L", "LED_A"),      # S3 illuminator drive
    "6":  ("N",), "7": ("N",), "8": ("N",), "9": ("N",),
    "10": ("N",), "11": ("N",), "12": ("N",),
    "13": ("L", "USBDM2"),     # USB D- via R6 22R
    "14": ("L", "USBDP2"),     # USB D+ via R7 22R
    "15": ("L", "IO3"),        # BOOT strap (R3 pull-up)
    "16": ("L", "IO46"),       # strap (R5 pull-down)
    "17": ("N",), "18": ("N",), "19": ("N",), "20": ("N",),
    "1":  ("PR", "GND"),       # GND left bottom: stub + rail at stub end
    "40": ("P", "GND"),        # GND bottom left
    "28": ("N",), "29": ("N",), "30": ("N",), "31": ("N",),
    "32": ("N",), "33": ("N",), "34": ("N",), "35": ("N",),
    "37": ("L", "TXD0"),       # UART0 TX -> header
    "36": ("L", "RXD0"),       # UART0 RX <- header
    "38": ("L", "ADC_S3"),     # ADC1_CH1 <- S3
    "39": ("L", "ADC_S2"),     # ADC1_CH0 <- S2
    "27": ("L", "BOOT"),       # boot strap (R2 pull-up + SW1)
    "26": ("L", "IO45"),       # VDD_SPI strap (R4 pull-down)
    "24": ("L", "ST_LED"),     # status LED drive
    "25": ("N",), "21": ("N",), "22": ("N",),
    "23": ("L", "DFF_Q"),      # IO21 <- U8.5 direct q race bitstream (F2)
    "41": ("P", "GND"),        # EPAD
}

STUB = 2.54


def u1_symbol():
    """Emit U1 ESP32-S3-WROOM-1 with per-pin attachments (rot 0)."""
    out = []
    a = out.append
    for num, name, etype, side, dy in U1_PINS:
        px = U1_X + (-12.70 if side == "L" else 12.70)
        py = U1_Y - dy
        spec = U1_ATT[num]
        kind = spec[0]
        where = f"U1.{num}"
        ang = 0 if side == "L" else 180
        dx, dyy = _STUB[ang]
        if kind == "P":
            a(rail(spec[1], px, py))
            _net(spec[1], where)
        elif kind == "N":
            a(nc(px, py))
        elif kind == "PR":
            a(wire(px, py, px + dx * STUB, py + dyy * STUB))
            a(rail(spec[1], px + dx * STUB, py + dyy * STUB))
            _net(spec[1], where)
        elif kind == "L":
            a(wire(px, py, px + dx * STUB, py + dyy * STUB))
            a(label(spec[1], px + dx * STUB, py + dyy * STUB))
            _net(spec[1], where)
        else:
            raise ValueError(spec)
    a(_symbol_instance(
        "QSSC:ESP32-S3-WROOM-1", "U1", "ESP32-S3-WROOM-1-N8R8",
        U1_X, U1_Y, 0, 1, {num for (num, _, _, _, _) in U1_PINS},
        "Espressif:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1 module", True,
        ref_xy=(153.67, 85.09), val_xy=(153.67, 176.53)))
    register_ic("U1", "QSSC:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8R8")
    return "".join(out)
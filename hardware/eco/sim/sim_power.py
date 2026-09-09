# -*- coding: utf-8 -*-
"""sim_power.py — power budget, LDO headroom, USB-C contract, EN RC,
boot-strap audit for the QSSC-ECO board (pre-bring-up, task: "simulate the
power stage").

All rails are treated in the no-WiFi regime (docs/eco/DESIGN.md: the
firmware never enables WiFi/BT)."""

import json
import math

from eco_sim_const import (CONDITIONED_FRACTION, ESP32S3_ACTIVE_NO_RF,
                           ESP32S3_BOOT_PEAK, ME6211_DROPOUT_100MA,
                           ME6211_IMAX, ME6211_IQ, Q, V_3V3, V_VBUS_MIN,
                           V_VBUS_NOM)

OUT = {}


def rail_loads():
    """Static 3V3-rail current budget, no-WiFi regime.

    Grades: ESP32-S3 = B (datasheet), 74HC dynamic = B/C (C V f estimate),
    LED/zener = C (design currents)."""
    rows = []
    rows.append(("U1 ESP32-S3 active no-RF", ESP32S3_ACTIVE_NO_RF, "B"))
    # U3+U4 = 2 dual op-amps = 4 amplifiers
    rows.append(("U3/U4 TLV9002 quiescent (4 amps)",
                 4 * 0.6e-3, "B"))
    # 74HC04/74HC86: 6 active ring/buffer gates + 4 grounded spare gates.
    # Dynamic power C V^2 f per gate: ~15 pF, ~20 MHz aggregate toggling.
    rows.append(("U5/U6/U7 74HC dynamic (rings + pump driver)",
                 10 * 15e-12 * V_3V3 ** 2 * 20e6, "C"))
    # LED currents: D6 power LED (R21/R22 not here; D6/D7 via R20/R23/R24
    # 1k/10k rows) -> design currents:
    rows.append(("D5 S3 illuminator @1 mA", 1.0e-3, "C"))
    rows.append(("D6/D7 LEDs (power + status) @2 mA", 2.0e-3, "C"))
    rows.append(("ME6211 Iq", ME6211_IQ, "B"))
    # Pump input current: P_out(zener) / V3V3 with lossless charge
    # transfer  I3v3 ~ I_z * VPUMP/V3V3 (approx, losses -> slightly higher)
    vpump_est = 5.85
    iz_est = (vpump_est - 5.1) / 1e3
    rows.append((f"pump input current (I_z ~ {iz_est*1e3:.2f} mA @ {vpump_est} V)",
                 iz_est * vpump_est / V_3V3, "C"))
    total = sum(v for (_, v, _) in rows)
    return rows, total


def simulate():
    rows, i_3v3 = rail_loads()
    p_3v3 = i_3v3 * V_3V3

    # LDO: efficiency ~ Vout/Vin - Iq; dropout margin at worst VBUS.
    vdo_head = V_VBUS_MIN - V_3V3 - ME6211_DROPOUT_100MA
    i_vbus_avg = (p_3v3 / V_VBUS_NOM) * 1.08   # 8% LDO overhead
    i_vbus_peak = (ESP32S3_BOOT_PEAK + (i_3v3 - ESP32S3_ACTIVE_NO_RF)) \
        * V_3V3 / (0.95 * V_VBUS_MIN)

    # USB-C: 2x 5.1k Rd (R21/R22) -> default USB power contract.
    # USB-C default = 5 V / 500 mA (no PD negotiation) -> check budget.
    usb_c_default_ma = 500.0

    # EN soft-start: R1 10k pull-up, C15 1u -> RC = 10 ms.
    en_rc = 10e3 * 1e-6

    # Boot straps (verified in the schematic netlist, M2a):
    straps = {
        "IO0 (BOOT, R2 pull-up + SW1)": "high -> SPI boot",
        "IO45 (R4 pull-down)": "low -> VDD_SPI = 3.3 V",
        "IO46 (R5 pull-down)": "low -> required",
        "IO3 (R3 pull-up)": "high (JTAG sel, default)",
    }

    # Per-source rate budget from sim (filled by the other modules; the
    # number here is the S4+conditioner invariant only).
    kept_floor = CONDITIONED_FRACTION  # informational

    OUT.update({
        "grade": "sim_power v1",
        "i_3v3_typ_a": round(i_3v3, 6),
        "p_3v3_typ_w": round(p_3v3, 4),
        "budget_rows": [
            {"item": n, "i_3v3_a": round(v, 6), "grade": g}
            for (n, v, g) in rows],
        "ldo": {
            "part": "ME6211C33 (SOT-23-5)",
            "dropout_headroom_v": round(vdo_head, 3),
            "current_limit_a": ME6211_IMAX,
            "ok": vdo_head > 0.3 and i_3v3 < ME6211_IMAX * 0.5,
        },
        "usb_c": {
            "contract": "default 5 V / 500 mA (Rd 5.1k x2)",
            "i_vbus_avg_a": round(i_vbus_avg, 4),
            "i_vbus_peak_boot_a": round(i_vbus_peak, 4),
            "ok": i_vbus_peak < 0.5 * 0.8,
        },
        "en_rc_ms": en_rc * 1e3,
        "straps": straps,
        "kept_floor_vs_raw": kept_floor,
    })

    checks = [
        ("3V3 current < 50% LDO limit",
         i_3v3 < ME6211_IMAX * 0.5),
        ("dropout headroom >= 300 mV at worst VBUS",
         vdo_head >= 0.3),
        ("VBUS boot peak < 80% of 500 mA default contract",
         i_vbus_peak < 0.4),
        ("EN RC delay >= 1 ms (module needs ms-scale EN)",
         en_rc >= 1e-3),
    ]
    OUT["checks"] = [
        {"name": n, "pass": bool(p)} for (n, p) in checks]
    OUT["all_pass"] = all(p for (_, p) in checks)
    return OUT


if __name__ == "__main__":
    r = simulate()
    print(json.dumps(r, indent=2))
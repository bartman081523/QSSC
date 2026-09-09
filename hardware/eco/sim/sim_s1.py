# -*- coding: utf-8 -*-
"""sim_s1.py — S1 dual-ring XOR + PCNT jitter model (analytic Monte-Carlo).

Topology as generated (tools/eco_zone_s1.py):

    RING_A: U5 3-inverter ring (74HC04 units 1-3, R1A/R1B nets)
    RING_B: U6 5-inverter ring (74HC04 units 1-5, R2A..R2D nets)
    U5 unit 4 buffers RING_B -> PUMP_CLK (feeds the charge pump)
    U7 unit 1: XOR(RING_A, RING_B) -> S1_XOR -> GPIO4 (U1.4), PCNT input

Model: each ring's period is the sum of its gate delays; thermal noise
causes cycle-to-cycle phase jitter, which ACCUMULATES as a random walk
(phase diffusion): sigma_t(T) = sigma_c * sqrt(f * T) for a gate time T.
The XOR output toggles at f_A + f_B (rising edges); PCNT counts them for
a gate T.  The count LSB is random only through the accumulated phase
jitter: sigma_N = f_total * sigma_t(T).

FINDING (pre-bring-up, flagged for M3/G1): the count-LSB entropy is
jitter-limited.  With HC04-class jitter (sigma_c ~ 10-50 ps per period)
the gate time needed for sigma_N >= 1 is ~1-3 s -> the ">= 100 kbit/s"
plan figure is NOT supported by this topology as drawn.  The deterministic
part of the count (f_total * T) is equidistributed (looks random in weak
tests) but carries ~0 min-entropy — the honesty register must state that.
The classic fix (DFF sampling / race-events, e.g. 74HC74 sampling RING_A
with RING_B) reaches ~10^5-10^6 bit/s but needs a part not in the BOM.
"""

import json
import math
import os

import numpy as np

from eco_sim_const import (JITTER_HC04_C2C, RING_A_STAGES, RING_B_STAGES,
                           TPD_HC04_3V3, TPD_HC04_SPREAD)

HERE = os.path.dirname(os.path.abspath(__file__))

F_A = 1.0 / (2.0 * RING_A_STAGES * TPD_HC04_3V3)     # ~15.2 MHz
F_B = 1.0 / (2.0 * RING_B_STAGES * TPD_HC04_3V3)     # ~9.1 MHz


def sigma_t(gate_t, sigma_c, f):
    """Phase-diffusion jitter of a ring after gate time T [s]."""
    return sigma_c * math.sqrt(f * gate_t)


def monte_carlo_lsb_entropy(f_total, gate_t, sigma_c, n_bits=200_000,
                            seed=4242):
    """Simulate PCNT counts with phase-diffusion jitter and measure the
    empirical min-entropy of the LSB stream."""
    rng = np.random.default_rng(seed)
    n_periods = int(gate_t * f_total)
    # jitter accumulates as sqrt(k) over the gate: sigma_N = f*sigma_c*sqrt(f*T)
    sigma_n = f_total * sigma_c * math.sqrt(f_total * gate_t)
    # deterministic beat: the MCU gates with its own clock (quantized T),
    # so the mean count is an exact multiple only when gate_t*T is exact;
    # model the LSB of a Gaussian count
    counts = np.round(n_periods + rng.normal(0.0, sigma_n, n_bits))
    lsb = (counts.astype(np.int64) & 1).astype(np.float64)
    p1 = float(lsb.mean())
    p_max = max(p1, 1.0 - p1)
    # worst-case runs (min-entropy proxy): H_inf of the bit stream
    h_inf = -math.log2(max(p_max, 1e-12))
    # autocorrelation of consecutive LSBs (deterministic-beat detector);
    # a constant stream (sigma_n ~ 0) has zero variance -> define corr = 0
    if lsb.std() == 0.0 or lsb[:-1].std() == 0.0:
        lag1 = 0.0
    else:
        lag1 = float(np.corrcoef(lsb[:-1], lsb[1:])[0, 1])
        if not math.isfinite(lag1):
            lag1 = 0.0
    return {"sigma_n": sigma_n, "p1": p1, "h_inf_bit": h_inf,
            "lag1_corr": lag1}


def simulate():
    f_total = F_A + F_B
    sweeps = []
    for sigma_c_ps in (5.0, 10.0, 20.0, 50.0):
        for gate_ms in (0.1, 1.0, 10.0, 100.0):
            gate_t = gate_ms * 1e-3
            mc = monte_carlo_lsb_entropy(f_total, gate_t,
                                         sigma_c_ps * 1e-12)
            rate = mc["h_inf_bit"] / gate_t
            sweeps.append({
                "sigma_c_ps": sigma_c_ps,
                "gate_ms": gate_ms,
                "sigma_n_counts": round(mc["sigma_n"], 3),
                "p1": round(mc["p1"], 3),
                "h_inf_per_bit": round(mc["h_inf_bit"], 3),
                "h_inf_rate_bps": round(rate, 1),
                "lag1_corr": round(mc["lag1_corr"], 3),
            })
    # best case: the max over the sweep
    best = max(sweeps, key=lambda r: r["h_inf_rate_bps"])
    # deterministic-beat check: with sigma_n << 1 the LSB sequence is a
    # fixed phase pattern (min-entropy ~ 0) — find where the sim shows it
    weak = next(r for r in sweeps if r["sigma_n_counts"] < 0.5)

    # DFF-sampling alternative estimate (NOT in BOM — 74HC74 would be needed)
    # race window per RING_B period: RING_A traverses (t_pd_B + jitter) of
    # its own period -> race probability ~ (t_edge + jitter)/T_B
    t_edge = TPD_HC04_3V3
    race_rate = F_B * (t_edge + 10e-12) / (1.0 / F_A)
    # = f_A * f_B * (t_edge + jitter): ~ 1.4e6 events/s upper bound;
    # metastable-capture fraction ~ 50% -> conservative:
    dff_rate = 0.5 * F_A * F_B * (t_edge + 10e-12)

    checks = [
        ("ring frequencies: A ~ 15 MHz, B ~ 9 MHz, XOR toggle ~ 24 MHz",
         14e6 < F_A < 17e6 and 8e6 < F_B < 10e6),
        ("PCNT-LSB entropy is jitter-limited: best swept gate yields "
         "< 150 bit/s (plan claim of >= 100 kbit/s NOT supported)",
         best["h_inf_rate_bps"] < 150.0),
        ("deterministic-beat regime exists (sigma_n < 0.5 gives "
         "h_inf ~ 0 while weak tests pass)",
         weak["h_inf_per_bit"] < 0.05),
        ("DFF-sampling alternative would reach 1e5-1e6 bit/s",
         1e5 <= dff_rate <= 2e6),
    ]
    out = {
        "grade": "sim_s1 v1 (analytic phase diffusion + Monte-Carlo LSB)",
        "topology": "3-inv ring (U5) XOR 5-inv ring (U6) -> U7.1 -> "
                    "GPIO4 PCNT; U5D buffers RING_B -> PUMP_CLK",
        "params": {
            "f_a_mhz": round(F_A / 1e6, 2),
            "f_b_mhz": round(F_B / 1e6, 2),
            "f_xor_toggle_mhz": round(f_total / 1e6, 2),
            "tpd_spread": TPD_HC04_SPREAD,
        },
        "sweep_rows": sweeps,
        "best_case": best,
        "deterministic_beat_example": weak,
        "dff_alternative_estimate_bps": round(dff_rate, 0),
        "dff_alternative_note": "74HC74 DFF (RING_B clocks a sample of "
                                "RING_A) would give ~1e6 bit/s of race "
                                "events but is NOT in the BOM as drawn.",
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
        "note": "S1 as drawn (PCNT count-LSB) is entropy-poor: the raw "
                "count is deterministic, only thermal phase diffusion "
                "carries randomness.  This is a DESIGN FINDING, not a "
                "sim artifact: keep S1 as a secondary/clock source and "
                "either add a DFF sampler (M2b) or re-scope the S1 plan "
                "claim before G1.",
    }
    with open(os.path.join(HERE, "s1_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    r = simulate()
    print(json.dumps(r, indent=2))
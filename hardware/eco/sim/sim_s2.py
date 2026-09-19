# -*- coding: utf-8 -*-
"""sim_s2.py — S2 zener-avalanche channel, frequency-domain noise sim
(numpy, no SPICE — the dominant noise terms (zener excess noise, Johnson)
are not in any SPICE model).

Topology as generated (tools/eco_zone_s2.py):

    ZN -(r_z)- C10 100n -+-> S2IN -> U3.1 (+) input;  R11 1M S2IN->VREF
    U3.1 non-inverting: R10 1k (S2FB->VREF) + R9 100k (S2FB->out)
        -> gain A = 1 + R9/R10 = 101
    output -> R16 1k + C13 10n low-pass -> ADC_S2 (IO1, ADC1_CH0)

Note (corrects the M2a-era working notes): this is a POSITIVE-gain stage
(101 V/V), not an inverting -100 stage, and the coupling high-pass corner
is 1/(2*pi*R11*C10) = 1.6 Hz, not tens of kHz.

Noise budget at the output, integrated over the closed-loop bandwidth:

  zener excess noise (Sv, swept, Grade C -- G1 measures)
  R11 1M Johnson at the + input (Grade A)          ~129 nV/sqrt(Hz)
  TLV9002 voltage noise x noise gain (Grade B)      ~18 nV/sqrt(Hz)
  R9/R10 Johnson at the output (Grade A)            ~41 / ~0.4 nV/sqrt(Hz)
  ESP32-S3 ADC input noise (Grade C)                 ~2.5 LSB rms
"""

import json
import math
import os

import numpy as np

from eco_sim_const import (ADC_BITS, ADC_FS_MAX, ADC_LSB, ADC_NOISE_LSB,
                           CONDITIONED_FRACTION, S2_C_COUPLE, S2_C_LP,
                           S2_R_BIAS_A, S2_R_BIAS_B, S2_R_FEEDBACK, S2_R_LP,
                           S2_ZENER_PSD_SWEEP_NV, TLV9002_EN, TLV9002_GBW,
                           gauss_entropy_sigma, johnson_v_1hz)

HERE = os.path.dirname(os.path.abspath(__file__))

GAIN = 1.0 + S2_R_FEEDBACK / S2_R_BIAS_A        # 101 V/V
NG = GAIN                                        # noise gain, + input drive
F_AMP = TLV9002_GBW / NG                         # ~9.9 kHz closed-loop BW
F_LP = 1.0 / (2.0 * math.pi * S2_R_LP * S2_C_LP)  # 15.9 kHz
F_HP = 1.0 / (2.0 * math.pi * S2_R_BIAS_B * S2_C_COUPLE)  # ~1.6 Hz
F_HI = min(F_AMP, F_LP)


def h_hp(f):
    """|H| of zener -> S2IN (C10 series, R11 to AC ground, r_z ~ 0)."""
    wc = 2.0 * math.pi * f
    return 1.0 / np.hypot(1.0, 1.0 / (wc * S2_C_COUPLE * S2_R_BIAS_B))


def out_sigma_rms(sv_hz, f_corner):
    """Output rms noise in V for zener PSD sv [V/sqrt(Hz)] with 1/f corner
    f_corner (0 = pure white).  Integrates every term over 0.1 Hz..F_HI.
    Returns (sigma_total, sigma_zener_only)."""
    f = np.logspace(-1, math.log10(F_HI), 4000)
    # transfer: signal gain GAIN, amp first-order rolloff, output LP, HP
    a_sig = GAIN / np.sqrt(1.0 + (f / F_AMP) ** 2) \
        / np.sqrt(1.0 + (f / F_LP) ** 2) * h_hp(f)
    p_z = np.trapezoid(
        (sv_hz * np.sqrt(1.0 + (f_corner / np.maximum(f, 1e-2))) * a_sig)
        ** 2, f)
    # R11 Johnson drives the + input -> x GAIN (amp rolloff applies)
    p = p_z + np.trapezoid((johnson_v_1hz(S2_R_BIAS_B) * a_sig) ** 2, f)
    # op-amp en: noise gain NG, output LP applies
    ng_f = NG / np.sqrt(1.0 + (f / F_AMP) ** 2)
    p += np.trapezoid((TLV9002_EN * ng_f / np.sqrt(1.0 + (f / F_LP) ** 2))
                      ** 2, f)
    # feedback resistors: R9 appears ~1x, R10 ~GAIN*(R9/(R9+R10)) at output
    p += np.trapezoid(np.full(f.size, johnson_v_1hz(S2_R_FEEDBACK) ** 2), f)
    r10_term = johnson_v_1hz(S2_R_BIAS_A) * GAIN * (
        S2_R_BIAS_A / (S2_R_FEEDBACK + S2_R_BIAS_A))
    p += np.trapezoid(np.full(f.size, r10_term ** 2), f)
    return math.sqrt(float(p)), math.sqrt(float(p_z))


def bits_from_sigma(sigma_v):
    """Conservative bits/sample for a Gaussian at the ADC (differential
    entropy bound), including the ADC's own input noise."""
    sigma_total = math.sqrt(sigma_v ** 2 + (ADC_NOISE_LSB * ADC_LSB) ** 2)
    return gauss_entropy_sigma(sigma_total, ADC_LSB), sigma_total


def simulate():
    rows = []
    for f_corner in (0.0, 1e3, 10e3):
        for sv_nv in S2_ZENER_PSD_SWEEP_NV:
            sv = sv_nv * 1e-9
            sig, sig_z = out_sigma_rms(sv, f_corner)
            zener_share = sig_z ** 2 / sig ** 2
            bits, sigma_total = bits_from_sigma(sig)
            raw_rate = ADC_FS_MAX * bits
            # decorrelated (Nyquist-bound) rate: a 9.9 kHz-bandwidth source
            # produces only ~2*B new independent samples per second
            indep_rate = 2.0 * F_HI * bits
            rows.append({
                "sv_nv_per_rtHz": sv_nv,
                "f_corner_1f": f_corner,
                "sigma_out_mv": round(sig * 1e3, 3),
                "sigma_total_lsb": round(sigma_total / ADC_LSB, 2),
                "zener_share_of_var": round(min(zener_share, 1.0), 3),
                "bits_per_sample": round(bits, 2),
                "raw_bit_rate_kbps": round(raw_rate / 1e3, 1),
                "indep_bit_rate_kbps": round(indep_rate / 1e3, 1),
                "cond_bit_rate_kbps": round(
                    indep_rate * CONDITIONED_FRACTION / 1e3, 1),
            })
    # nominal operating point: middle of the zener-noise sweep
    nominal = next(r for r in rows
                   if r["sv_nv_per_rtHz"] == 200.0 and r["f_corner_1f"] == 0)
    checks = [
        ("zener channel BW = min(GBW/gain, R16/C13) = ~9.9 kHz",
         9_000 < F_HI < 11_000),
        ("HP corner 1.6 Hz (R11 1M bias, C10 100n coupling)",
         1.0 < F_HP < 2.5),
        ("nominal sigma_total >= 3 LSB rms (source must dominate the ADC "
         "noise floor, ADC ~2.5 LSB Grade C)",
         nominal["sigma_total_lsb"] >= 3.0),
        ("nominal decorrelated rate >= 20 kbit/s (plan target 5-20 kbit/s)",
         nominal["indep_bit_rate_kbps"] >= 20.0),
        ("output swing: 10 sigma < VREF headroom (1.65 V)",
         10 * nominal["sigma_out_mv"] * 1e-3 < 1.65),
    ]
    out = {
        "grade": "sim_s2 v1 (frequency-domain, numpy)",
        "topology": "non-inverting x101 (R9 100k / R10 1k), C10 100n + "
                    "R11 1M bias, LP 15.9 kHz -> ADC1_CH0 (IO1)",
        "params": {
            "gain_vv": round(GAIN, 1),
            "f_amp_khz": round(F_AMP / 1e3, 2),
            "f_lp_khz": round(F_LP / 1e3, 2),
            "f_hp_hz": round(F_HP, 2),
            "r11_johnson_nv": round(johnson_v_1hz(S2_R_BIAS_B) * 1e9, 1),
            "adc_noise_lsb": ADC_NOISE_LSB,
            "adc_fs_max": ADC_FS_MAX,
        },
        "sweep_rows": rows,
        "nominal": nominal,
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
        "note": "zener excess-noise PSD is Grade C: the sweep brackets the "
                "literature range for 5.1 V zeners at < 1 mA; G1 (M3) "
                "measures the actual device.",
    }
    with open(os.path.join(HERE, "s2_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    r = simulate()
    print(json.dumps(r, indent=2))
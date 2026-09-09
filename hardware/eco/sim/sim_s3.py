# -*- coding: utf-8 -*-
"""sim_s3.py — S3 shot-noise photodiode channel (numpy, frequency-domain).

Topology as generated (tools/eco_zone_s3.py):

    D5 green LED (525 nm) -> R18 330R -> IO5 (LED_A), ~1 mA
    D4 BPW34 (photodiode) biased by light only (cathode GND, anode
      TIA_IN ~ VREF)
    U4.1 transimpedance amp: R12 470k || C11 4.7p (TIA_IN -> S3TIA),
      VREF-biased; gain = R12, BW = GBW/(noise gain)
    C12 100n AC-couples S3TIA -> S3IN2; R15 1M biases S3IN2 to VREF
    U4.2 second stage: R13 10k (S3FB->VREF) + R14 1M (S3FB->S3OUT)
      -> gain -R14/R13 = -100 (inverting around VREF; sim finding F1:
      the earlier -24 put the signal below the ADC noise floor)
    output S3OUT -> R17 1k + C14 10n LP -> ADC_S3 (IO2, ADC1_CH1)

Physics: shot noise of the photocurrent (QUANTUM-ORIGIN, the only such
channel on this board) dominates the TIA input noise for I_ph > ~0.5 uA.
Gate G4 = measured noise-vs-current exponent 0.5 +- 0.1 (M3).

Saturation bound (hard design limit): the first stage output sits at
VREF - I_ph * R12 and must stay inside the TLV9002 output range
(Grade B: ~0.1 V to rail), so

    I_ph_max = (V_3V3 - TLV9002_RAIL_HEAD - VREF) / R12  ~ 3.3 uA
"""

import json
import math
import os

import numpy as np

from eco_sim_const import (ADC_BITS, ADC_FS_MAX, ADC_LSB, ADC_NOISE_LSB,
                           BPW34_CJ_BIAS1V65, BPW34_DARK_I,
                           BPW34_RESP_525NM, CONDITIONED_FRACTION,
                           LED_RADIANT_1MA, LED_VF_525_1MA, Q, S3_ADC_FS,
                           S3_C_AC, S3_C_F, S3_C_LP, S3_GAIN2, S3_R_F,
                           S3_R_LP, TLV9002_EN, TLV9002_GBW,
                           TLV9002_RAIL_HEAD, V_3V3, gauss_entropy_sigma,
                           johnson_i_1hz, johnson_v_1hz, shot_i_1hz)

HERE = os.path.dirname(os.path.abspath(__file__))

VREF = V_3V3 / 2.0
I_PH_MAX = (V_3V3 - TLV9002_RAIL_HEAD - VREF) / S3_R_F     # ~3.3 uA
F_TIA_ZF = 1.0 / (2.0 * math.pi * S3_R_F * (S3_C_F + BPW34_CJ_BIAS1V65))
# noise-gain plateau above the R_f/Zf crossover: 1 + C_d/C_f
NG_TIA = 1.0 + BPW34_CJ_BIAS1V65 / S3_C_F
F_TIA_CL = TLV9002_GBW / NG_TIA                            # ~105 kHz
F_LP = 1.0 / (2.0 * math.pi * S3_R_LP * S3_C_LP)           # 15.9 kHz
F_STAGE2 = TLV9002_GBW / S3_GAIN2                          # ~10 kHz (F1)
F_HP2 = 1.0 / (2.0 * math.pi * S3_C_AC * (S3_GAIN2 * 1e3))  # C12 & R13*G
F_HI = min(F_TIA_CL, F_LP, F_STAGE2)


def i_ph_from_coupling(d_mm, phi_led=LED_RADIANT_1MA):
    """Photocurrent for LED-PD distance d (Lambertian radiant intensity,
    BPW34 7.5 mm2 active area).  Grade C: coupling geometry dominates."""
    a_pd = 7.5e-6
    d = d_mm * 1e-3
    p_pd = phi_pd = phi_led * a_pd / (2.0 * math.pi * d * d)
    return p_pd * BPW34_RESP_525NM


def tia_out_sigma(i_ph, fs):
    """Chain output rms noise [V] at S3OUT for a given photocurrent:
    shot + R12 Johnson + op-amp en at the TIA input, noise-gain peaking
    from C_d, then the stage-2 gain with its own GBW/gain rolloff
    (F1: at gain -100 the 10 kHz stage-2 bandwidth, not the 15.9 kHz
    output LP, closes the band)."""
    f = np.logspace(0, math.log10(F_TIA_CL), 3000)
    zf = S3_R_F / np.sqrt(1.0 + (2.0 * math.pi * f * S3_R_F * S3_C_F) ** 2)
    # noise gain of the TIA stage for op-amp en: 1 + |Zf|*w*Cd
    ng = 1.0 + zf * 2.0 * math.pi * f * BPW34_CJ_BIAS1V65
    lp = 1.0 / np.sqrt(1.0 + (f / F_LP) ** 2)
    g2 = S3_GAIN2 / np.sqrt(1.0 + (f / F_STAGE2) ** 2)
    # input current noises -> output via Zf (shot dominates for I_ph > .5u)
    i_n = np.sqrt((shot_i_1hz(i_ph + BPW34_DARK_I)) ** 2
                  + johnson_i_1hz(S3_R_F) ** 2)
    p = np.trapezoid((i_n * zf * lp * g2) ** 2, f) \
        + np.trapezoid((TLV9002_EN * ng * lp * g2) ** 2, f)
    # stage-2 resistor noise at the output (R13 x-gain, R14 ~1x; both
    # negligible vs the amplified photodiode signal, kept for completeness)
    p += np.trapezoid(np.full(f.size,
                              (johnson_v_1hz(10e3) * g2) ** 2), f)
    p += np.trapezoid(np.full(f.size,
                              (johnson_v_1hz(1e6) * lp * (g2 / S3_GAIN2))
                              ** 2), f)
    return math.sqrt(float(p))


def bits_and_rate(sig, fs=S3_ADC_FS):
    sigma_total = math.sqrt(sig ** 2 + (ADC_NOISE_LSB * ADC_LSB) ** 2)
    bits = gauss_entropy_sigma(sigma_total, ADC_LSB)
    indep_rate = min(2.0 * F_HI, fs) * bits
    return bits, indep_rate, sigma_total


def simulate():
    rows = []
    # coupling distance sweep (the geometry is a build decision)
    for d_mm in (5.0, 8.0, 10.0, 15.0, 20.0):
        i_ph = i_ph_from_coupling(d_mm)
        sat = i_ph > I_PH_MAX
        # chain output: stage-2 gain and its GBW/gain rolloff live inside
        # tia_out_sigma (sim finding F1)
        sig_2 = tia_out_sigma(i_ph, S3_ADC_FS)
        bits, indep_rate, sigma_total = bits_and_rate(sig_2)
        rows.append({
            "led_pd_distance_mm": d_mm,
            "i_ph_uA": round(i_ph * 1e6, 3),
            "saturates_first_stage": bool(sat),
            "sigma_out_mv": round(sig_2 * 1e3, 3),
            "sigma_total_lsb": round(sigma_total / ADC_LSB, 2),
            "shot_share_of_var": round(
                min(1.0, (shot_i_1hz(i_ph) / math.sqrt(
                    shot_i_1hz(i_ph) ** 2 + johnson_i_1hz(S3_R_F) ** 2
                    + (TLV9002_EN / max(S3_R_F, 1e-9)) ** 2)) ** 2), 3),
            "bits_per_sample": round(bits, 2),
            "indep_bit_rate_kbps": round(indep_rate / 1e3, 1),
            "cond_bit_rate_kbps": round(
                indep_rate * CONDITIONED_FRACTION / 1e3, 1),
        })
    # G4 self-test model: sigma vs I_ph exponent, shot-dominated regime
    i_sweep = np.array([0.2, 0.5, 1.0, 2.0, 3.0]) * 1e-6
    sig_sweep = np.array([tia_out_sigma(i, S3_ADC_FS) for i in i_sweep])
    # fit log-log slope (should be ~0.5 where shot noise dominates)
    slope = np.polyfit(np.log(i_sweep), np.log(sig_sweep), 1)[0]

    nominal = next(r for r in rows
                   if r["led_pd_distance_mm"] == 10.0)
    checks = [
        ("first-stage saturation bound I_ph_max ~ 3.3 uA (R12 470k, "
         "VREF-centered)", 3.0e-6 < I_PH_MAX < 3.6e-6),
        ("at 10 mm coupling the shot term dominates the TIA input noise "
         "(share > 0.8) -> G4 exponent measurable",
         nominal["shot_share_of_var"] > 0.8),
        ("at 10 mm coupling: no first-stage saturation",
         not nominal["saturates_first_stage"]),
        ("TIA closed-loop BW >= 50 kHz (GBW / (1 + Cd/Cf))",
         F_TIA_CL > 50e3),
        ("stage-2 BW (GBW/gain) ~ 10 kHz closes the band (finding F1)",
         8e3 < F_STAGE2 < 12e3),
        ("sigma_total >= 3 LSB at nominal coupling (above ADC floor)",
         nominal["sigma_total_lsb"] >= 3.0),
        ("modeled G4 exponent in the swept range: 0.5 +- 0.15",
         0.35 <= slope <= 0.65),
    ]
    out = {
        "grade": "sim_s3 v1 (frequency-domain, numpy)",
        "topology": "BPW34 + 525 nm LED (R18 330R, ~1 mA) -> TIA "
                    "(R12 470k || C11 4.7p) -> C12 100n -> x-100 stage "
                    "(R14 1M / R13 10k, finding F1) -> LP 15.9 kHz -> "
                    "ADC1_CH1 (IO2)",
        "params": {
            "i_ph_max_uA": round(I_PH_MAX * 1e6, 2),
            "tia_ng_plateau": round(NG_TIA, 1),
            "f_tia_cl_khz": round(F_TIA_CL / 1e3, 1),
            "f_stage2_khz": round(F_STAGE2 / 1e3, 1),
            "f_lp_khz": round(F_LP / 1e3, 2),
            "led_current_ma": round((V_3V3 - LED_VF_525_1MA) / 330 * 1e3, 2),
            "g4_shot_regime_i_min_uA": 0.5,
        },
        "coupling_sweep": rows,
        "g4_exponent_model": {
            "i_ph_sweep_uA": [round(i * 1e6, 2) for i in i_sweep],
            "sigma_mv": [round(s * 1e3, 3) for s in sig_sweep],
            "fitted_exponent": round(float(slope), 3),
            "caveat": "exponent 0.5 holds only where shot noise dominates; "
                      "G4 must measure at I_ph >= ~1 uA and subtract the "
                      "dark (op-amp/Johnson) floor.",
        },
        "nominal": nominal,
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
        "note": "coupling geometry (LED-PD distance) is Grade C and is the "
                "main unknown; the sweep brackets 5-20 mm.  G1 (M3) "
                "measures the real assembly; R18 (330R) is the tuning "
                "element if the photocurrent lands too high/low.",
    }
    with open(os.path.join(HERE, "s3_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    r = simulate()
    print(json.dumps(r, indent=2))
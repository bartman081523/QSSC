# -*- coding: utf-8 -*-
"""Shared constants for the QSSC-ECO pre-bring-up simulation suite.

Every parameter carries a provenance grade (carried over from the plan's
evidence-grade convention, docs/eco/DESIGN.md):

  A  exact physics / SI constant
  B  datasheet value (typ)
  C  literature estimate or design assumption -- swept in the sim, decided
     by G1 measurement on real hardware (M3)
"""

import math

# --- physical constants (A) ------------------------------------------------
Q = 1.602_176_634e-19          # elementary charge [C]  (A)
K_B = 1.380_649e-23            # Boltzmann [J/K]        (A)
T_ABS = 300.0                  # room temperature [K]
KT = K_B * T_ABS               # ~4.14e-21 J

# --- supply (B) ------------------------------------------------------------
V_VBUS_NOM = 5.0               # USB VBUS nominal (B)
V_VBUS_MIN = 4.75              # USB spec floor (B)
V_3V3 = 3.3                    # ME6211C33 output (B)
ME6211_IQ = 55e-6              # ME6211 quiescent (B, ~50-100 uA)
ME6211_DROPOUT_100MA = 0.16    # dropout @ 100 mA [V] (B)
ME6211_IMAX = 0.5              # current limit [A] (B)

# --- MCU (B) ---------------------------------------------------------------
ESP32S3_ACTIVE_NO_RF = 0.045   # active @240 MHz, no radio, typ [A] (B)
ESP32S3_BOOT_PEAK = 0.12       # boot/reset transient peak [A] (B/C)
# ADC: ESP32-S3 SAR 12-bit, 3.3 V full scale.  Noise floor ~2-3 LSB rms
# reported by the community (no official spec) -> Grade C, measured at G1.
ADC_BITS = 12
ADC_LSB = V_3V3 / 4095
ADC_NOISE_LSB = 2.5            # C: input-referred ADC noise, rms LSB
ADC_FS_MAX = 40_000            # C: usable sample rate, single channel, S2

# --- op-amp TLV9002 (B) -----------------------------------------------------
TLV9002_GBW = 1.0e6            # gain-bandwidth [Hz] (B)
TLV9002_EN = 18e-9             # voltage noise density [V/sqrt(Hz)] (B, @1k)
TLV9002_IQ = 0.6e-3            # per amplifier quiescent [A] (B)
TLV9002_RAIL_HEAD = 0.1        # output swing to rail @ light load [V] (B)

# --- S1 rings (B/C) ---------------------------------------------------------
TPD_HC04_3V3 = 11e-9           # propagation delay 74HC04 @3.3V, typ [s] (B)
TPD_HC04_SPREAD = 0.25         # process/temperature spread, +-25% (C)
JITTER_HC04_C2C = 10e-12       # cycle-to-cycle jitter per stage [s] (C)
RING_A_STAGES = 3
RING_B_STAGES = 5

# --- charge pump (B/C) -------------------------------------------------------
HC04_R_OUT = 50.0              # 74HC04 output drive resistance [ohm] (B/C)
BAT54_VF_1MA = 0.22            # Schottky Vf @ ~1 mA (B)
BAT54_MODEL = "IS=3.4e-8 N=1.05 RS=0.9 CJO=12p M=0.33 BV=30 IBV=1u"  # B
BZX55C5V1_MODEL = ("IS=5e-14 N=1.0 RS=45 BV=5.1 IBV=1m CJO=250p")    # B
BZX55_RZ = 45.0                # zener dynamic resistance @ ~0.5 mA [ohm] (C)

# --- S2 zener chain ----------------------------------------------------------
# R9 100k feedback, R10 1k -> VREF, R11 1M -> VREF (bias), C10 100n coupling,
# R16 1k + C13 10n low-pass, then ADC1_CH0 (IO1).
S2_R_FEEDBACK = 100e3
S2_R_BIAS_A = 1e3              # R10
S2_R_BIAS_B = 1e6              # R11
S2_C_COUPLE = 100e-9           # C10
S2_R_LP = 1e3                  # R16
S2_C_LP = 10e-9                # C13
# Zener excess-noise PSD is NOT in any SPICE model -> swept (C, G1 decides):
S2_ZENER_PSD_SWEEP_NV = [10.0, 50.0, 200.0, 500.0, 1000.0]

# --- S3 shot-noise TIA --------------------------------------------------------
# R12 470k feedback + C11 4.7p, D4 BPW34, stage 2 gain -R14/R13 = -100
# (sim finding F1: -24 put the signal below the ADC noise floor),
# C12 100n + R13 10k bias, R17 1k + C14 10n LP, then ADC1_CH1 (IO2).
S3_R_F = 470e3                 # R12
S3_C_F = 4.7e-12               # C11
S3_GAIN2 = 100.0               # R14 1M / R13 10k (F1)
S3_C_AC = 100e-9               # C12 (with R13 10k -> ~159 Hz HP)
S3_R_LP = 1e3                  # R17
S3_C_LP = 10e-9                # C14
BPW34_RESP_525NM = 0.35        # responsivity [A/W] @ 525 nm (B)
BPW34_CJ_BIAS1V65 = 40e-12     # junction capacitance @ ~1.65 V [F] (B)
BPW34_DARK_I = 2e-9            # dark current [A] (B)
LED_VF_525_1MA = 2.95          # green LED Vf @ 1 mA [V] (C)
LED_RADIANT_1MA = 0.2e-3       # radiant flux @ 1 mA [W] (C, wide spread)
S3_ADC_FS = 40_000             # C: usable sample rate, single channel

# --- S1 gate / conditioning ---------------------------------------------------
VN_YIELD = 0.25                # first-bit VN, worst-case 1/4 (A: p!=.5 -> .25)
SHA_FACTOR = 48.0 / 32.0       # conditioner compression (B: pipeline choice)
CONDITIONED_FRACTION = VN_YIELD / SHA_FACTOR  # kept/raw = 0.167, matches M1


def johnson_v_1hz(r):
    """Johnson-Nyquist voltage noise density of R [V/sqrt(Hz)]  (A)."""
    return math.sqrt(4.0 * KT * r)


def johnson_i_1hz(r):
    """Johnson current noise density of R [A/sqrt(Hz)]  (A)."""
    return math.sqrt(4.0 * KT / r)


def shot_i_1hz(i_dc):
    """Schottky shot-noise current density [A/sqrt(Hz)]  (A)."""
    return math.sqrt(2.0 * Q * i_dc)


def gauss_entropy_sigma(sigma, lsb):
    """First-order entropy bound of a Gaussian in units of LSBs
    (differential entropy, not min-entropy): log2(sigma*sqrt(2*pi*e)/lsb)."""
    if sigma <= 0.0:
        return 0.0
    return max(0.0, math.log2(sigma * math.sqrt(2.0 * math.pi * math.e) / lsb))
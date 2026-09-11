# -*- coding: utf-8 -*-
"""eco_texts.py — title block, zone titles and engineering notes for the
QSSC-ECO EntropyCore schematic (gen_eco_sch.py)."""

TITLE_BLOCK = {
    "title": "QSSC-ECO EntropyCore",
    "date": "2026-09-11",
    "rev": "v0.1-m2a",
    "company": "QSSC fork (bartman081523)",
    "comments": [
        "Sources: S1 ring-osc XOR -> IO4 | S2 zener avalanche -> IO1 | "
        "S3 BPW34 shot-noise -> IO2 | S4 internal TRNG",
        "F2: 74HC74 race sampler U8 (RING_A x RING_B) -> DFF_Q on IO21, "
        "direct q readout (sim/hdl V2 cross-engine basis)",
        "Plan: qssc-fork-eco-qrng (M2) - branch fork/eco-qrng",
        "ERC: benign input-pin-not-driven warnings pinned to ignore in "
        "eco_entropycore.kicad_pro",
        "G6 gate: ERC 0 errors / 0 warnings before PCBWay order",
    ],
}

ZONE_TITLES = [
    ("QSSC-ECO ENTROPYCORE", 20.32, 25.4, 2.54, True),
    ("ESP32-S3-WROOM-1-N8R8 - entropy sources S1-S4", 20.32, 29.21, 1.27, False),
    ("POWER", 20.32, 35.56, 1.27, True),
    ("ESP32-S3", 119.38, 73.66, 1.27, True),
    ("S1 RING-OSCILLATOR XOR", 215.9, 25.4, 1.27, True),
    ("S1 DFF RACE SAMPLER (F2)", 364.49, 35.56, 1.27, True),
    ("S2 ZENER AVALANCHE", 20.32, 152.4, 1.27, True),
    ("S3 SHOT-NOISE PHOTODIODE (G4)", 127, 152.4, 1.27, True),
    ("HEADERS", 243.84, 152.4, 1.27, True),
]

NOTES = [
    "1. S1: U5 3-inverter ring (RING_A) + U6 5-inverter ring (RING_B) XORed by "
    "U7.1 -> S1_XOR -> IO4 (PCNT). Unused gates: inputs tied to GND, outputs "
    "no-connect. SOIC-14 power pins not drawn: U5/U6 pin14=3V3, pin7=GND, "
    "decoupled by C5-C7 (100n) and C16 (10u).",
    "2. Charge pump (S2 bias): PUMP_CLK -C17- M1; D3 clamps the M1 trough to "
    "the 3V3 rail (A=pin1 to 3V3, K=pin3 to M1); D2 rectifies M1 peaks to "
    "VPUMP (approx 6 V); R8 1k biases the BZX55C5V1 (ZN approx 5 V).",
    "3. S2 chain: C10 AC-couples ZN into S2IN; U3.1 inverts with gain approx "
    "-100 (R9 100k / R10 1k); R16 + C13 low-pass to ADC_S2 (IO1).",
    "4. S3 chain: D4 BPW34 reverse-biased (K at TIA_IN), illuminated by D5 "
    "through R18 330R from LED_A (IO5). TIA: R12 470k || C11 4.7p; second "
    "stage gain approx -100 (R14 1M / R13 10k; sim finding F1 - the x24 "
    "stage sat below the ADC noise floor); R17 + C14 to ADC_S3 (IO2). "
    "G4 gate: noise-vs-current exponent 0.5 +/- 0.1.",
    "5. VREF = 3V3/2 via R23/R24 (10k each), buffered by U3.2 -> VREFB, "
    "R25 100R + C20 10u decouple VREF for both ADC channels and op-amps.",
    "6. IO35/IO36/IO37 (pins 28-30) are the N8R8 octal PSRAM bus -> NC. "
    "Footprints provisional until DRC; BAT54 SOT-23 pad map: pin1 = A, "
    "pin3 = K; SHLD tied to GND at a single point.",
    "7. F2 decision (2026-09-11): U8 74HC74 race-window sampler - RING_A -> "
    "1D, RING_B -> 1CLK, 1Q -> DFF_Q (IO21, direct q readout). Basis: "
    "sim/hdl V2 cross-engine MC (iverilog, 5/5 configs PASS): PCNT gate-LSB "
    "path 97 bit/s (no gain vs the XOR chain); the deliverable path is the "
    "raw q bitstream, approx 1e6 race bits/s at h approx 0.97 bit/race - "
    "conditioning/estimator design and the G1 measurement are follow-up. "
    "FF2 tied off (PRE/CLR -> 3V3, D/CLK -> GND, outputs NC). Pinout per "
    "TI SCLS094F; U8 pin14=3V3, pin7=GND, decoupled by C21. Ring tap loads "
    "(+1 HC input per ring) sit inside the 5-12.5 MHz pump-validated band.",
]

NOTE_Y0 = 228.6
NOTE_DY = 3.27
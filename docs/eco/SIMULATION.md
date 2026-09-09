# QSSC-ECO — pre-bring-up simulation report

Physics + electronics simulation of the generated schematic, run before any
layout work (bridge M2a → M2b). Everything below is reproducible from
`hardware/eco/sim/` (see its README); raw results live next to the scripts
as JSON. Provenance grades: **A** exact physics, **B** datasheet, **C**
literature/design assumption (swept — G1 replaces with measurement at M3).

## Executive summary

| Check | Result |
|-------|--------|
| Power budget (3V3 84.5 mA typ, LDO/VBUS/EN/straps) | PASS |
| S2 zener channel (×101, nominal) | PASS — 3.6 LSB, ~77 kbit/s indep |
| S3 shot-noise channel (after F1 fix) | PASS — 4.0 LSB, shot share 0.88 |
| S1 ring-XOR → PCNT (as drawn) | **FAIL** — jitter-limited, see F2 |
| Charge pump + zener bias (as drawn, C17 = 100 nF) | PASS — VPUMP 5.83 V, I_z 0.71 mA, see F3 |
| Schematic changes applied | R14 240k→1M0 (F1); none from the pump (F3) |

Of the two pre-fix failures, S1 (F2) is a genuine design finding; the pump
"failure" (F3) was a simulation artifact — a v1 deck with the zener D1
wired forward — and the corrected deck passes as drawn. The real design
finding (F1) was folded back into the schematic generator before M2b,
cheaply. Board-order risk is therefore not affected by any of this; the
remaining Grade-C unknowns (zener excess-noise PSD, LED–PD coupling
geometry, ADC noise) are the ones G1 measures on hardware.

## Findings (consolidated)

### F1 — S3 gain below ADC floor (APPLIED: R14 240k → 1M0)

At the nominal coupling (10 mm) the ×24 second stage produced
σ_out = 0.70 mV = 0.86 LSB — *below* the ESP32-S3 ADC's own noise
(~2.5 LSB rms, Grade C). The observable shot share would have been ~11%
and the G4 exponent (noise ∝ √I) would have been biased toward 0 — the
only quantum-origin channel on the board would have been unmeasurable.

With R14 = 1M0 (gain ×100, stage-2 BW = GBW/100 ≈ 10 kHz as the new
band-limit): σ_out = 2.55 mV = **4.0 LSB**, shot share 0.88, 4.1 bit/sample
→ ~81 kbit/s indep raw → ~13.5 kbit/s conditioned (0.167 factor). All 7
S3 checks pass. Verified by `sim_s3.py` re-run; ERC 0/0 after regeneration.

### F2 — S1 PCNT-LSB is jitter-limited (DECISION BEFORE M3)

Phase-diffusion model (σ_c = 5–50 ps per HC04 gate, Grade C): the PCNT
count-LSB min-entropy is O(0.01–0.7 bit/gate); the best swept case
(σ_c = 50 ps, 10 ms gate) yields **~71 bit/s**. The plan's "≥ 100 kbit/s
from S1" is **not supported** by this topology. Worse: in the
deterministic-beat regime (σ_N < 0.5 counts) the LSB stream passes weak
tests (p1 = 0.5, lag-1 = 0) with ≈ 0 real min-entropy — exactly the
false-confidence case the honesty register exists for.

Options (decide before M3/G1):
1. **Re-scope S1** to a clock/monitor role (honesty register updated
   accordingly) — no hardware change.
2. **Add a 74HC74 DFF sampler** (RING_B samples RING_A edge-on-edge,
   race events ≈ f_A·f_B·t_pd ≈ 1e6/s): reaches ~10⁵–10⁶ bit/s but adds a
   part not in the BOM and one more net to audit.

### F3 — charge pump verified as drawn (NO CHANGE)

The first pump run reported a ratchet-limited stage (VPUMP ≈ 5.0–5.2 V,
I_z < 0.2 mA). That verdict came from a v1 deck with the zener D1 wired
*forward* (anode at ZN): the diode clamped ZN at ~0.8 V, stole ~4 mA and
dragged VPUMP down — a deck bug, not a board defect. With D1 correctly in
breakdown (cathode at ZN), the as-drawn C17 = 100 nF gives, across the
whole 5.0–12.5 MHz RING_B spread:

- VPUMP = 5.85 / 5.83 / 5.81 V at 5.0 / 9.09 / 12.5 MHz
- I_z = 0.73 / 0.71 / 0.69 mA (BZX55C5V1 needs ≥ 0.2 mA, ~1 mA is ideal)
- ripple < 10 µV pp on the 10 µF reservoir; M1 swings 3.0–6.1 V (D3
  trough clamp at 3V3 − Vf confirmed); port peaks ≤ 7.9 mA < 25 mA

The C17 sweep also settles the *direction* of the design lever: larger
C17 → more zener current (220p 0.19 mA FAIL · 470p 0.50 · 1n 0.59 ·
10n 0.64 · 100n 0.71 mA). A linearized doubler model (τ = R_out·C17 =
5 µs ≫ 55 ns half-period ⇒ "ratchet-limited") predicts the opposite
ordering and is outside its validity regime here — the real device curves,
not the linear model, set the operating point. **C17 stays 100 nF; no
schematic change.**

### F4 — S2 attribution: zener share must be measured, not assumed

Across the whole zener-PSD sweep (10 nV…1 µV/√Hz, 1/f corners 0–10 kHz) the
S2 chain stays ≥ ~20 kbit/s conditioned-relevant rate — because the R11
1M Johnson term (129 nV/√Hz at the ×101 + input, Grade A) fills the channel
even if the zener runs quiet. Nominal (200 nV/√Hz white): σ_total = 3.6 LSB,
zener share 0.70, ~77 kbit/s indep raw → ~12.8 kbit/s conditioned. The
*physics attribution* (S2 = avalanche vs thermal) is therefore a G1
measurement (e.g. bias-current dependence), not a construction guarantee.

## Simulation methodology notes

- ngspice decks are **generated** per run (`sim_pump.py`) — diode models
  BAT54/BZX55C5V1 (Grade B), HC04 drive as PULSE behind 50 Ω (Grade C).
  Power-up is modelled as a 1 ms rail ramp (PWL), not instant-on, so the
  measured peaks are steady-state, not turn-on artifacts.
- S2/S3 noise integration is frequency-domain (numpy) because the dominant
  noise terms (zener excess noise, shot noise) are not in any SPICE model;
  integration runs over the full closed-loop band of the chain.
- "indep bit rate" is the Nyquist-bound decorrelated rate (2·BW·bits),
  not the naive fs·bits — 1/f noise is correlated between 40-kSPS samples.
  Conditioned rate = indep × 0.167 (VN 0.25 × SHA 48→32; matches the M1
  measured kept/raw = 0.1668).
- S1 phase diffusion: σ_N = f_total·σ_c·√(f_total·T), Monte-Carlo LSB
  min-entropy over 200k gates per point (seeded, reproducible).

## Simulation inventory

| File | Result JSON | Tool |
|------|-------------|------|
| `hardware/eco/sim/sim_power.py` | `power` section in `sim_results.json` | analytic |
| `hardware/eco/sim/sim_pump.py` | `pump_results.json` | ngspice |
| `hardware/eco/sim/sim_s1.py` | `s1_results.json` | numpy Monte-Carlo |
| `hardware/eco/sim/sim_s2.py` | `s2_results.json` | numpy FD |
| `hardware/eco/sim/sim_s3.py` | `s3_results.json` | numpy FD |

Re-run everything: `cd hardware/eco/sim && python3 run_all.py`.
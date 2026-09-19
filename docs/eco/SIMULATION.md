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
| Pump cross-engine (qucsator_rf 1.0.7, V3) | PASS — 7/7 configs, Δvp_avg ≤ 6.4 mV, see V3 |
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

Cross-engine update (V1, `hardware/eco/sim/hdl/`, iverilog 13.0-1): the
Verilog Monte-Carlo of the REAL topology (two rings → XOR → 80 MHz
sampling synchroniser → counter) corrects the false-confidence direction
of the numpy reference. At σ_c = 5–20 ps the numpy model sits in its
deterministic regime (σ_n = 0.06–0.24 counts → p1 = h = 0), while the
measured two-ring structure keeps σ_N = 809–2,757 counts (drift-modulated
coincidence recovery) and the gate-LSB alive (p1 ≈ 0.50, h ≈ 0.89–1.0 bit
per 10 ms gate → ~90–100 bit/s). At σ_c = 50 ps both engines agree on p1
(0.462 vs 0.391) while σ_N still differs by ~570× (attribution column,
not a check). All four V1 check failures are attributed (see the
cross-engine section below); none is unexplained, no deck bug survived
the audit, and F2's headline conclusion (S1 ≪ 100 kbit/s) stands for both
engines. The false-confidence *risk* moves from "σ_N < 0.5 counts" to
"phase-memory across gates beyond lag-1" — the estimator's lag-1 only,
so long-range correlation remains a G1 measurement question.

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

## Cross-engine verification (V1/V2, iverilog 13.0-1, no Docker)

`hardware/eco/sim/hdl/` re-materialises the S1 chain as **generated
Icarus Verilog testbenches** (every half-period of every inverter drawn
individually, σ_half = σ_c/√2 composing to exactly σ_c period jitter and
the same phase-diffusion constant as the numpy model). Checks, seeds and
bands are **pre-registered** in each driver and committed before the
first entropy run (Anti-Sharpshooter); band changes only as new
explicitly versioned experiments.

### V1 — dual-ring XOR vs. `s1_results.json` (sim_hdl.py v2, commit 29bda47)

Configs c50/c20/c10/c5/c50s, 500 gates à 10 ms, plus a σ_c = 0 baseline.
Pre-registered checks: count-rate window, h_inf ∈ [0, 1] bit, p1 parity
with the numpy reference (band 0.25), jitter-dominance (σ_N ≥ 2× baseline).

| Config | measured σ_N | numpy σ_n | p1 (hdl/ref) | h_inf (hdl) | checks |
|--------|--------------|-----------|--------------|-------------|--------|
| c50 | 341.6 | 0.597 | 0.462 / 0.391 | 0.894 | PASS |
| c20 | 808.6 | 0.239 | 0.494 / 0.037 | 0.983 | FAIL → attributed |
| c10 | 1605.1 | 0.119 | 0.538 / 0.000 | 0.894 | FAIL → attributed |
| c5  | 2756.5 | 0.060 | 0.500 / 0.000 | 1.000 | FAIL → attributed |
| c50s | 41.0 (base 27.96) | 0.597 | 0.508 / 0.391 | 0.977 | FAIL → attributed |

Attributions (deck-bug audit before any design claim; two deck bugs were
found and fixed pre-entropy — ps→fs unit bug and the falsified i.i.d.
recovery band, commits e13c757 → 29bda47):

- **c20/c10/c5 p1-parity FAIL**: the numpy reference models the XOR as
  ONE effective oscillator and has no coincidence mechanism; in its
  deterministic regime (σ_n < 0.5 counts) it predicts p1 = h = 0. The
  real two-ring structure random-walks the relative phase across the
  whole gate (one walk, first-passage structure — the i.i.d. recovery
  model measured 4.4× too small), recovers ~3.8k of the 60,606
  coincidence pairs per gate at ALL swept σ_c (recovered fraction
  0.062–0.064), and keeps σ_N in the 10³ range → LSB entropy alive.
  The reference is **conservative** (underestimates entropy) at σ_c ≤ 20
  ps; the measured signature σ_N·σ_c ≈ 1.6e4 (const) marks the
  drift-modulated structure class.
- **c50s jitter-dominance FAIL**: with ±25 % per-inverter spread the
  rings are incommensurate — no systematic coincidence grid, no recovery
  (+4.3 counts only); the σ_c = 0 baseline variance (27.96) is the
  truncation of the long non-periodic beat, and jitter adds 1.5×, not
  the ≥ 2× the check's premise (tiny deterministic baseline) assumed.
  Check premise does not hold for this structure class; the config
  stays a Grade-C spread probe.
- **Board-level direction unchanged**: per-gate-LSB rate ~90–100 bit/s
  (h_inf 0.89–1.0 bit/10 ms gate) — still ≪ 100 kbit/s by ~1000×, both
  engines agree on that conclusion.

No unattributed cross-engine discordance → no Mind falsifier triggered.

### V2 — 74HC74 DFF sampler (sim_dff.py)

Second generated iverilog testbench: RING_A → D, RING_B → CLK, behavioural
DFF with metastability aperture AP (race ⇔ D edge within ±AP of the CLK
edge → random bit), PCNT counts q rising edges per 10 ms gate.  Reference:
`sim_s1.dff_alternative_estimate_bps` = 758,264 (analytic, commit
d576511).  Version trail: v1 race-rate checks all FAILed → deck-bug audit
found a cumulative-column averaging bug (~250× inflation) and a hand-model
error (fifth F3 instance: the deck's event ordering means exact
coincidences never race, measured ap11_j0 = 2/3·F_B and ap1n_j0 = 0); v2
re-registered the race model with the measured step and re-ran all 5
configs.

| Config | race/gate (measured vs model) | p1 | h_inf [bit/gate] | checks |
|--------|------------------------------|-----|------------------|--------|
| ap11_j50  | 60,662 vs 60,661 (0.002 %) | 0.512 | 0.966 | PASS |
| ap1n_j50  | 5,363 vs 5,510 (−2.7 %)    | 0.678 | 0.561 | PASS |
| ap100p_j50| 541 vs 551 (−1.8 %)        | 0.640 | 0.644 | PASS |
| ap11_j0   | 60,606 vs 60,606 (exact)   | 0.500 | 1.000 | PASS |
| ap1n_j0   | 0 vs 0 (exact)             | 0.970 | 0.044 | PASS |

All 5 configs PASS under the pre-registered bands.  Findings:

- **PCNT readout**: the DFF option delivers 97 bit/s (ap11_j50) —
  indistinguishable from the plain XOR chain (~90–100 bit/s, V1).  The
  F2 plan's "~10⁵–10⁶ bit/s" and the analytic 758,264 bps conflate
  race-event rate with deliverable bits (attribution, not a check
  failure).
- **Direct q readout**: the mechanism races at 6.07e6/s (2/3 of CLK
  edges at AP = 11 ns), per-race p1 = 0.512 → h ≈ 0.97 bit/race, lag-1
  −0.047 — a GPIO bit-stream readout would access ~10⁶ raw race bits/s;
  the readout choice, not the mechanism, limits the deliverable.
  Per-race-bit independence beyond gate-level lag-1 is unmeasured (this
  deck outputs counts only).
- ap1n_j0: zero races, deterministic pattern (p1 = 0.97, h = 0.044 bit) —
  the false-confidence case, now measured directly.

**F2 decision (2026-09-11): 74HC74 race-window sampler adopted.**  U8
(74HC74 dual D-FF, SOIC-14) is now on the schematic: RING_A → 1D, RING_B →
1CLK, 1PRE/1CLR → 3V3, 1Q → DFF_Q → IO21 (direct q readout); FF2 tied off
(PRE/CLR → 3V3, D/CLK → GND, outputs NC); decoupled by C21.  Rationale:
the cross-engine basis says PCNT gate-LSB gains nothing (97 bit/s ≈ XOR
chain) while the direct q bitstream is the only ~Mbit/s path (6.07e6
races/s × h ≈ 0.97 bit/race); PCNT-LSB stays as the fallback input
(IO4).  Honest caveats recorded: per-race independence beyond gate-level
lag-1 (−0.047) is **unmeasured**; the conditioning/estimator design for
the raw bitstream is follow-up firmware work, and the G1 measurement
remains the arbiter of any deliverable claim.  Added ring tap loads
(+1 HC input per ring) sit inside the 5–12.5 MHz pump-validated sweep
band (V3).  Schematic: rev v0.1-m2a, ERC 0/0, netlist audited (DFF_Q =
U1.23+U8.5+TP7.1); pinout verified against TI SCLS094F §5.  Details:
`hardware/eco/sim/hdl/README.md`.

### V3 — charge-pump cross-engine with qucsator (Qucs-S)

`hardware/eco/sim/qucs/` re-simulates the F1-applied, F3-passed pump deck
with **qucsator_rf 1.0.7** (Qucs-S 26.1.1 AppImage) against the settled
50 ms ngspice reference rows (`ngspice_ref_50ms.json`). Two SPICE-family
engines agreeing on the design findings is the mandate; *unattributed
discordance* is the falsifier. The driver, settle gate and checks were
pre-registered (commit `bd30b3e`) **before** the first entropy-relevant
run (anti-sharpshooter).

Result: **7/7 configs all_pass** (pilot f9p09_c100n 5/5 checks, then all
7 pre-registered configs concurrent). vp_avg |Δ| vs ngspice ≤ 6.4 mV
(band 150 mV; largest Δ is the 220 pF config — the same one that needed
the registered 24 ms settle extension, consistent with its longest-tau
settle), I_z ratios 0.993–1.012 (band 0.5–2.0), M1 min ≥ 2.9814 V
(trough clamp confirmed), diode/port peaks ≤ 7.57 mA (band 25 mA).
Attributed engine-level differences (non-gated, named per the mandate):
vp_pp numerical ripple 6–13× higher on qucsator (24–148 µV vs 5.3–9.5 µV,
both ≪ 50 mV — rejected-step noise floor, not a deck or model
difference), peak currents −0.4…−8 %, and vz_avg tracks ngspice to
≤ 0.6 mV on every config (the monotone C17-sweep and f-sweep trends are
reproduced exactly).

Ledger highlights (full version in `hardware/eco/sim/qucs/README.md`):
deck bugs caught by audit, not tuning (v1 D2 written reversed → pilot
vp_ss ≈ 0.0001 V; qucsconv PWL/PULSE defects); only `relaxTSR="yes"`
survives the zener-knee regime (trap/Gear/relaxTSRH/relaxTSRL abort with
singular Jacobian); soft ramp edges **rejected** for pass A — they shift
the settle trajectory −0.4 V (a physics change masquerading as a solver
choice); wall cost ≈ non-convergence restarts, output grid is
output-only (0.5 ns vs 5 ns probe: identical). Raw numbers in
`qucs_results.json`; wall ≈ 2.9 h for all 7 configs concurrent.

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
| `hardware/eco/sim/hdl/sim_hdl.py` | `hdl_results.json` | iverilog 13.0-1 (V1 cross-engine) |
| `hardware/eco/sim/hdl/sim_dff.py` | `dff_results.json` | iverilog 13.0-1 (V2 DFF) |
| `hardware/eco/sim/qucs/sim_qucs.py` | `qucs_results.json` | qucsator_rf 1.0.7 (V3 pump cross-engine) |
| `hardware/eco/sim/sim_s3.py` | `s3_results.json` | numpy FD |

Re-run everything: `cd hardware/eco/sim && python3 run_all.py`.
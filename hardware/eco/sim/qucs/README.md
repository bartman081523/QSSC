# QSSC-ECO — qucsator cross-engine validation of the charge pump

Cross-engine leg of `../sim_pump.py`: the same pump deck (F1-applied R14, F3
pass-as-drawn) is re-simulated with **qucsator_rf 1.0.7** (Qucs-S 26.1.1
AppImage) and compared against the settled 50 ms ngspice reference rows in
`ngspice_ref_50ms.json`. Two SPICE-family engines agreeing on the design
findings is the cross-engine mandate; *unattributed discordance* between them
is the falsifier — any mismatch must be resolved to a named cause (deck bug,
model difference, solver artifact) before it may be argued away.

Pre-registration: the driver, settle parameters, grid and pass/fail checks
were committed (`bd30b3e`) **before** the first v3 entropy-relevant run
(anti-sharpshooter: post-hoc changes are allowed only as versioned
re-registrations, never silently after seeing results).

## Run

```bash
cd hardware/eco/sim/qucs
export QUCSATOR=/path/to/qucsator_rf        # AppImage extract, not on PATH
python3 sim_qucs.py pilot                   # single config f9p09_c100n
python3 sim_qucs.py ngspice                 # regenerate the 50 ms reference rows
python3 sim_qucs.py all                     # 7 configs, concurrent (one qucsator each)
```

`all` runs the 7 pre-registered configs concurrently via `multiprocessing.Pool`
(measured: qucsator wall time scales with non-convergence restarts in the
zener-knee regime, not with grid size — there is no solver knob left, so the
parallelism is across configs). Wall expectation ~1.5-2 h per config, all
configs in parallel on ≥ 7 cores.

## Structure

- **Pass A (settle)** — from zero ICs, hard-edge Vrect, `relaxTSR="yes"`,
  300 ns saved grid. Stop is pre-registered at **12 ms** (measured envelope
  τ ≈ 1.9-2.1 ms; drift over the final 100 µs window predicted ≈ 0.55 mV).
  Stationarity gate: drift < **2 mV**; on failure the stop doubles **once**
  to 24 ms (`max_extensions = 1`). The gate derivation is registered in
  `PRE_REGISTERED["settle"]["derivation"]`: pass B inherits the pass A IC
  error δ ≈ 0.99:1 into its 100 µs measurement window, and the vp_avg band
  of 0.15 V needs δ_IC ≤ 0.05 V → 2 mV drift ⇔ δ ≈ 0.038 V.
- **Pass B (measurement)** — 4.9-5.0 ms window, 0.5 ns grid, 200001 points,
  measured from 4.95 ms; C19/C18 start at pass A's vp_ss.
- **Checks** (per config, vs `ngspice_ref_50ms.json`): vp_avg |Δ| ≤ 0.15 V,
  I_z ratio ∈ [0.5, 2.0], vp_pp < 50 mV, M1 min > 2.9 V, diode peaks < 25 mA.

## Solver / deck ledger (all measured on the fixed deck)

- (a) Vrect: period = TH+TL with Tr/Tf inside; hard edges use TH=75n, TL=35n
  at 9.09 MHz.
- (b) Diode instances are `(cathode, anode)` in qucsator netlists — v1 wrote
  D2 reversed and the pilot read vp_ss ≈ 0.0001 V; caught by the deck-bug
  audit, not by tuning. qucsconv defects found: PWL → Vdc U="0", PULSE TH/TL
  accounting.
- (c) Explicit diode parameter sets (BAT54, BZX55C5V1), no model-card drift.
- (d) `.TR Start > 0` starts from a DC-OP at that time; capacitor `V=`
  overrides DC-OP → pass A bootstraps from zero ICs, pass B seeds pass A's
  vp_ss.
- (e) No PWL source in qucsator; the soft-start rail is DC 3.3 V (as ngspice
  after settle).
- (f) Source-current sign convention differs from ngspice.
- (g) `#` comments.
- (h)+(i) **Only `relaxTSR="yes"` survives on the fixed deck**: `trap`,
  `Method=Gear`, `relaxTSRH`, `relaxTSRL` all abort with
  `Jacobian singular at t = 3.035e-04` (first zener-knee crossing).
  `relaxTSR` + `Method=Gear` is byte-identical to `relaxTSR` (Gear ignored).
  vntol 1m/10m inert; MaxStep slower; MaxIter 50 slower / 200 neutral.
- (j) **Wall-cost mechanism**: hard vs DC-parity soft edges (Tr=Tf=20n) give
  *identical* rejection counts (2,220,651 / 4 ms) but 32× fewer
  non-convergences (2,869 vs 93,482) and 5.6× less wall (127 vs 709 s).
  Wall cost ≈ non-convergence restarts in the zener regime. Soft edges are
  **rejected** for pass A: they shift the settle trajectory −0.4 V at 4 ms
  (peak-detector charge per cycle is waveform-sensitive) — a physics change
  masquerading as a solver choice.
- (k) qucsator buffers the `.dat` and writes only at completion (killed runs
  leave nothing). `.TR Points` sets the saved grid exactly; the 300 ns grid
  keeps dats at ~16 MB/12 ms (v1's implicit 10 ns grid wrote 78-312 MB).

## Status

Pre-registered driver committed (`bd30b3e`); runtime-guard amendments
`(l)` (pass A) and `(m)` (pass B) plus two plumbing fixes landed
**before any multi-config run** — no physics parameter changed.

### Wall calibration (measured)

| leg | wall | mechanism |
|-----|------|-----------|
| pass A 4 ms | 709 s | 93k non-convergence restarts (~6 ms each) |
| pass A 12 ms | 5404 s | quadratic in stop (zener regime density) |
| pass B 100 µs @ 0.5 ns | ~3120 s | C17-relaxation transient: 593k non-convergences |
| pass B 100 µs @ 5 ns (probe) | 3114 s | **identical** → output grid is output-only |

### Pilot (f9p09_c100n) — all 5 pre-registered checks pass

Pass A: 12 ms, drift **0.862 mV < 2 mV** gate (predicted 0.55 mV, same
order), converged without extension, vp_ss 5.8100 V. Pass B (0.5 ns,
200001 pts, [4.95, 5.0] ms window):

| measure | qucsator | ngspice 50 ms | note |
|---------|----------|---------------|------|
| vp_avg | 5.8296 V | 5.8329 V | Δ −3.3 mV (band 150 mV) |
| iz_avg | 0.7068 mA | 0.7098 mA | ratio 0.995 (band 0.5-2.0) |
| vp_pp | 78.6 µV | 6.2 µV | both ≪ 50 mV; engine-level ripple difference, non-gated |
| m1_min | 2.9989 V | 2.9992 V | clamp at 3V3−Vf confirmed (band 2.9 V) |
| id2/id3/iclk pk | 4.66/4.72/7.54 mA | 4.71/4.74/7.90 mA | −0.4…−4.6 %, ≪ 25 mA |

### 7-config run — 7/7 all_pass, cross-engine agreement throughout

`sim_qucs.py all` (7 configs concurrent, one qucsator each): every config
converged in pass A (six at 12 ms; f9p09_c220p exercised the registered
extension — gate failed at 12 ms, doubled to 24 ms, drift 0.159 mV) and
passed all 5 checks. Full numbers in `qucs_results.json`.

| config | vp_avg qucs | vp_avg ngspice | Δ | iz ratio | m1_min | all_pass |
|--------|-------------|----------------|---|----------|--------|----------|
| f5_c100n | 5.8487 V | 5.8509 V | −2.2 mV | 0.997 | 3.0034 V | ✔ |
| f9p09_c100n | 5.8296 V | 5.8329 V | −3.3 mV | 0.996 | 2.9989 V | ✔ |
| f12p5_c100n | 5.8088 V | 5.8137 V | −4.9 mV | 0.993 | 2.9944 V | ✔ |
| f9p09_c10n | 5.8262 V | 5.8289 V | −2.6 mV | 0.997 | 2.9984 V | ✔ |
| f9p09_c1n | 5.7829 V | 5.7843 V | −1.4 mV | 0.998 | 2.9931 V | ✔ |
| f9p09_c470p | 5.7178 V | 5.7214 V | −3.6 mV | 0.995 | 2.9872 V | ✔ |
| f9p09_c220p | 5.5921 V | 5.5857 V | +6.4 mV | 1.012 | 2.9814 V | ✔ |

Attributed engine-level differences (all non-gated, named per the mandate):

- **vp_pp ripple**: qucsator 24–148 µV vs ngspice 5.3–9.5 µV (6–13× higher,
  both ≪ the 50 mV band). Engine-level numerical ripple, not a deck or model
  difference — the 50 ms ngspice reference settles finer than qucsator's
  rejected-step noise floor on the same netlist.
- **Peak currents** id2/id3/iclk: 4.60–4.66 / 4.65–4.76 / 7.24–7.57 mA vs
  ngspice 4.71 / 4.74 / 7.90 mA (−0.4…−8 %, band 25 mA).
- **vz_avg tracks ngspice to ≤ 0.6 mV** on every config (e.g. 5.1243 vs
  5.1244, 5.1035 vs 5.1029) — the monotone C17-sweep trend and the f-sweep
  trend are reproduced exactly.
- **Largest Δvp_avg** is the 220 pF config (+6.4 mV, band 150 mV) — the same
  config whose pass A needed the 24 ms extension; consistent with its
  longest-tau settle.

Pass A wall spread is C17-driven (larger C17 ⇒ longer non-convergence
transients): 3246 / 5564 / 7189 s for the 100 n configs (f5/f9.09/f12.5),
458 / 422 / 480 / 1386 s for the 10n/1n/470p/220p legs. `all` wall ≈ 2.9 h,
set by the slowest config.

Post-results ledger note **(n)** (probe Y, recorded in `sim_qucs.py`):
qucsator's `.TR Start` positions the DC-OP while integration still runs
0→Stop — pass B re-develops ~5 ms of transient from the pass-A-seeded OP
before its [4.95, 5.0] ms window; validity rests on the re-reached attractor,
confirmed by the iz agreement above.
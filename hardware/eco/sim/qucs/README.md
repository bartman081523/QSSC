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

7-config run + comparison table land here with the results commit.
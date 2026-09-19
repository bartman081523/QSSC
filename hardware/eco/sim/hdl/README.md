# hdl/ — V1 cross-engine check (Verilog Monte-Carlo vs. numpy reference)

`sim_hdl.py` re-materialises the S1 dual-ring XOR → PCNT chain as a generated
Icarus Verilog testbench (ring → ring → XOR → 80 MHz sampling synchroniser →
counter) and compares it against the pre-committed numpy model
(`../s1_results.json`, commit d576511). The numpy engine models the XOR
stream as ONE effective oscillator; the Verilog engine has no analytic
shortcut — every half-period of every inverter ring is drawn individually.
Any discordance must be attributed (deck bug / engine difference / design
finding), never absorbed.

## Mechanisms the second engine is there to expose

| # | Mechanism | Status in numpy reference |
|---|-----------|--------------------------|
| a | two-ring phase diffusion: σ_N² = (f_A³+f_B³)·σ_c²·T vs single-oscillator (f_A+f_B)³·σ_c²·T → predicted ratio ≈ 0.545 | absent (overestimates) |
| b | deterministic beat: equal t_pd → f_A:f_B = 5:3 exactly, beat 330 ns; 10 ms gate is not an integer number of beats | truncated away (`int(n_periods)`) |
| c | coincidence separation + sampler aperture: zero-jitter the XOR has 6 rising edges per beat = 181,818/gate, but the 11 ns LOW gaps between adjacent HIGH intervals make the 80 MHz sampler merge 2 of 30 rising edges per 132-sample alias window → deterministic baseline 169,697.08 ± 0.51; jitter separates the 60,606 coincidence pairs/gate by the relative-phase drift (ONE random walk across the whole gate) → short XOR pulses, recovered fraction drift-dependent | absent (no sampler stage, no coincidence grid) |
| d | anything else | — deck-bug audit before any design claim (F3 lesson) |

Mechanism (c) was measured by the deck-bug audit smoke runs (pre-entropy,
output discarded, post commit e13c757): baseline 169,697.08 ± 0.51
counts/gate (= 181,818 true rising edges × 28/30 — a "5 per beat / 151,515"
hand model was wrong, fourth F3 instance), jittered σ_c = 50 ps:
173,478 ± 262 (+3,781 recovered, p_rec = 0.062). The i.i.d.-Bernoulli
recovery model (σ_rec ≈ 59.5) was FALSIFIED by the measured σ_N = 262
(≈ 4.4×) — the relative phase is one random walk, not independent pairs.
At σ_c = 5 ps the engines discord in the other direction: numpy predicts
σ_n = 0.06 counts → p1 = h_inf = 0 (its "false-confidence regime"),
while the real topology + sampler gives σ_N = 3096, h_inf = 0.585 bit
(58.5 bit/s) — the coincidence mechanism keeps count variance alive even
at small σ_c. All attributed to the numpy model lacking mechanism (c).

## Provenance ledger

| Constant / assumption | Grade | Source / note |
|-----------------------|-------|---------------|
| TPD_HC04_3V3 = 11 ns | B | 74HC04 datasheet t_pd @ 3.3 V (`eco_sim_const.py`) |
| RING_A_STAGES = 3, RING_B_STAGES = 5 | B | schematic (generated, ERC 0/0) |
| σ_c = 5–50 ps cycle-to-cycle per ring | C | literature HC04 class; swept, never a point value |
| per-inverter t_pd spread ±25% | C | same grade as the sim suite; separate config c50s |
| PCNT input stage = 80 MHz sampling synchroniser | B | ESP32-S3 TRM (APB clock); 1-FF sampler model |
| σ_half = σ_c/√2 per half-period, i.i.d. Gaussian | A | composes to exactly σ_c period jitter and σ_c·√(f·T) phase diffusion; unit conversion ps→fs is ×1e3 (v1 used ×1e-3 → all jitter silently zero — found by the deck-bug audit, fixed pre-entropy) |
| beat = LCM(66 ns, 110 ns) = 330 ns | A | derived; measured independently by the σ_c = 0 baseline |
| recovery term N_c·p_rec·(1−p_rec), i.i.d. Bernoulli | C | FALSIFIED by the smoke (measured σ_N ≈ 4.4× the i.i.d. value); kept as an attribution column, not a check |
| p_rec = (mean_run − mean_base)/N_c | C | measured in-run, attribution only |
| estimator (p1, h_inf, lag-1) | — | line-for-line parity copy of `sim_s1.monte_carlo_lsb_entropy` |
| tool | — | iverilog/vvp 13.0-1 (Arch native, no Docker); generated TBs in `_build/` (gitignored), never hand-edited |

## Pre-registration

`PRE_REGISTERED` in `sim_hdl.py` fixes reference commit, gate time, the five
configs (c50/c20/c10/c5/c50s, seeds 4242–4246), n_gates = 500, the
zero-jitter baseline n_gates = 12, the check bands and the falsifier, all
committed before the first entropy run. Post-hoc band changes are only
allowed as a new explicitly versioned experiment (Anti-Sharpshooter).

Version trail: v1 (commit e13c757) carried the i.i.d. recovery band; the
deck-bug audit then found the unit bug and falsified the i.i.d. model.
v2 re-registers the checks on {count rate, h_inf bound, p1 parity,
jitter-dominance} before the first entropy run; no v1 band was ever
evaluated against an entropy run.

- all_pass in `hdl_results.json` is model self-consistency under the
  pre-registered bands — **never** a hardware go/no-go (G1/G4 are
  measurement gates).
- Falsifier: a config whose (p1, h_inf) cannot be reconciled with the
  numpy reference within the p1_parity_abs band, AND survives the
  deck-bug audit → unattributed cross-engine discordance; > 2× unexplained
  = ElectronicEngineeringMind falsifier.

## Run

```bash
cd hardware/eco/sim/hdl
python3 sim_hdl.py pilot   # timing only (3 gates, output discarded)
python3 sim_hdl.py all     # all pre-registered configs -> hdl_results.json
```

Wall time ≈ 5–6 min per config (500 gates à 10 ms of simulated ring time);
configs run sequentially.

## Results (v2 runs, 500 gates à 10 ms)

| Config | σ_N (measured) | numpy σ_n | p1 hdl/ref | h_inf | checks |
|--------|----------------|-----------|------------|-------|--------|
| c50 | 341.6 | 0.597 | 0.462 / 0.391 | 0.894 | PASS |
| c20 | 808.6 | 0.239 | 0.494 / 0.037 | 0.983 | FAIL → attributed (numpy lacks mechanism (c)) |
| c10 | 1605.1 | 0.119 | 0.538 / 0.000 | 0.894 | FAIL → attributed |
| c5 | 2756.5 | 0.060 | 0.500 / 0.000 | 1.000 | FAIL → attributed |
| c50s | 41.0 (base 27.96) | 0.597 | 0.508 / 0.391 | 0.977 | FAIL → attributed (premise inapplicable, incommensurate) |

Recovered coincidence fraction p_rec = 0.062–0.064 at ALL swept σ_c
(+3.8k of 60,606 pairs/gate); measured signature σ_N·σ_c ≈ 1.6e4
(different from constant) marks the drift-modulated structure class.  No
unattributed discordance — the cross-engine finding is that the numpy
reference is conservative (underestimates entropy) at σ_c ≤ 20 ps, and
the board-level ≪ 100 kbit/s conclusion stands for both engines.

## V2 — 74HC74 DFF sampler (`sim_dff.py`, race-window Monte-Carlo)

F2 option 2 materialised as a second generated iverilog testbench: RING_A →
D, RING_B → CLK, a behavioural DFF with metastability aperture AP (race ⇔ a
D edge within ±AP of the CLK edge; race resolves to a random bit, else the
sampled D), PCNT counts q rising edges per 10 ms gate.  Reference: the
analytic race estimate behind `sim_s1.dff_alternative_estimate_bps` =
758,264 (commit d576511).

Version trail: v1 pre-registered the uniform geometric race model and ran
all 5 configs; every race-rate check FAILed and the deck-bug audit
attributed both causes before any design claim — (1) an analysis bug:
race_cnt is dumped cumulative and v1 averaged the raw column (~250×
inflation; the pilot's per-gate deltas already matched the model), (2) a
hand-model error (fifth F3 instance): the deck's event ordering reads d
post-update but t_d_last pre-update, so EXACT coincidences never race.
v2 re-registered the race model with the measured σ_c = 0 step (AP ≤ 11 ns
→ 0, AP > 11 ns → 2/3·F_B, discriminated by two independent configs) and
the delta-corrected reader, and re-ran ALL configs as a new explicitly
versioned experiment; the v1 runs were never the basis of a design claim.

### Results (v2, 500 gates à 10 ms, all PASS)

| Config | race/gate (measured vs model) | mean count | p1 | h_inf [bit/gate] | bit/s |
|--------|------------------------------|------------|-----|------------------|-------|
| ap11_j50  | 60,662 vs 60,661 (0.002 %) | 22,745 | 0.512 | 0.966 | 97 |
| ap1n_j50  | 5,363 vs 5,510 (−2.7 %)    | 30,303 | 0.678 | 0.561 | 56 |
| ap100p_j50| 541 vs 551 (−1.8 %)        | 30,303 | 0.640 | 0.644 | 64 |
| ap11_j0   | 60,606 vs 60,606 (exact)   | 22,729 | 0.500 | 1.000 | 100 |
| ap1n_j0   | 0 vs 0 (exact)             | 30,303 | 0.970 | 0.044 | 4 |
| baseline (AP = 0, σ_c = 0) | 0 | 30,303.08 ± 0.29 | 0.917 | 0.126 | — |

Findings (attribution columns, deck-bug audit clean):

- **Through the PCNT gate-LSB estimator the DFF adds nothing over the
  plain XOR chain**: 97 bit/s (ap11) vs ~90–100 bit/s (V1).  The F2
  plan's "~10⁵–10⁶ bit/s" and sim_s1's analytic 758,264 bps are NOT what
  the PCNT deliverable is; the analytic model conflated race-event rate
  with deliverable bits — attribution, not a check failure.
- **The mechanism itself races at 6.07e6/s** (2/3 of CLK edges at
  AP = 11 ns) with per-race p1 = 0.512 → h ≈ 0.97 bit/race and weak
  lag-1 (−0.047): a direct q bit-stream readout (GPIO sampling q instead
  of PCNT edge counting) would access ~10⁶ raw race bits/s.  The readout
  choice, not the race mechanism, limits the deliverable.  Per-race-bit
  independence beyond the gate-level lag-1 is NOT measured by this deck
  (counts only).
- **The σ_c = 0 step is measured, not assumed**: ap11_j0 = 60,606 =
  exactly 2/3·F_B·T and ap1n_j0 = 0 — the two configs discriminate the
  corrected branch uniquely.  Deck-vs-physics caveat: the deck's "exact
  coincidence never races" is an iverilog event-ordering property and
  conservative (a physical 74HC74 would be metastable at exact
  coincidence, adding random bits).
- ap1n_j0 (AP = 1 ns, σ_c = 0): zero races, deterministic pattern,
  p1 = 0.97, h = 0.044 bit — the estimator correctly exposes the
  deterministic pattern (the false-confidence case, now measured).
- σ_N attribution: ap11_j50 σ_N = 73.9 vs baseline 0.29 (race + jitter
  count variance); ap1n_j50 σ_N = 0.57 ≈ baseline — races too rare to
  matter at AP = 1 ns.

F2 decision (2026-09-11, user-delegated): **74HC74 race-window sampler
adopted** — the measurement basis above is the rationale.  PCNT gate-LSB
(IO4) stays as fallback; U8.1 (1D ← RING_A, 1CLK ← RING_B, 1Q → DFF_Q →
IO21) carries the direct q readout, whose conditioning/estimator design
and the per-race independence question remain open (out of scope for the
pre-registered decks here; G1 measurement is the arbiter).
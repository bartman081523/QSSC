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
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
| c | coincidence recovery: coincident edge pairs separate under jitter → short XOR pulses the 80 MHz sampler recovers (measured ~30% at σ_c = 50 ps) | absent (no sampler stage at all) |
| d | anything else | — deck-bug audit before any design claim (F3 lesson) |

Mechanism (c) was found by the throughput pilot (3 gates, timing-only,
entropy output discarded): zero-jitter baseline 151,515 counts/gate
(5 rising XOR edges per 330 ns beat — a hand model predicting 6/beat was
wrong, third instance of the F3 pattern), jittered pilot 169,697 → the
difference is recovered coincidence pulses. This was pre-registered as a
measured recovery term BEFORE the first entropy run.

## Provenance ledger

| Constant / assumption | Grade | Source / note |
|-----------------------|-------|---------------|
| TPD_HC04_3V3 = 11 ns | B | 74HC04 datasheet t_pd @ 3.3 V (`eco_sim_const.py`) |
| RING_A_STAGES = 3, RING_B_STAGES = 5 | B | schematic (generated, ERC 0/0) |
| σ_c = 5–50 ps cycle-to-cycle per ring | C | literature HC04 class; swept, never a point value |
| per-inverter t_pd spread ±25% | C | same grade as the sim suite; separate config c50s |
| PCNT input stage = 80 MHz sampling synchroniser | B | ESP32-S3 TRM (APB clock); 1-FF sampler model |
| σ_half = σ_c/√2 per half-period, i.i.d. Gaussian | A | composes to exactly σ_c period jitter and σ_c·√(f·T) phase diffusion |
| beat = LCM(66 ns, 110 ns) = 330 ns | A | derived; measured independently by the σ_c = 0 baseline |
| recovery term N_c·p_rec·(1−p_rec), i.i.d. Bernoulli | C | pre-registered approximation; if σ_N misses the band, attribution columns decide |
| estimator (p1, h_inf, lag-1) | — | line-for-line parity copy of `sim_s1.monte_carlo_lsb_entropy` |
| tool | — | iverilog/vvp 13.0-1 (Arch native, no Docker); generated TBs in `_build/` (gitignored), never hand-edited |

## Pre-registration

`PRE_REGISTERED` in `sim_hdl.py` fixes reference commit, gate time, the five
configs (c50/c20/c10/c5/c50s, seeds 4242–4246), n_gates = 500, the
zero-jitter baseline n_gates = 12, the check bands and the falsifier, all
committed before the first entropy run. Post-hoc band changes are only
allowed as a new explicitly versioned experiment (Anti-Sharpshooter).

- all_pass in `hdl_results.json` is model self-consistency under the
  pre-registered bands — **never** a hardware go/no-go (G1/G4 are
  measurement gates).
- Falsifier: a config whose (σ_N, p1, h_inf) cannot be reconciled with
  {zero-jitter baseline pattern + analytic two-ring diffusion + measured
  recovery} within the bands, AND survives the deck-bug audit → unattributed
  cross-engine discordance; > 2× band width = ElectronicEngineeringMind
  falsifier.

## Run

```bash
cd hardware/eco/sim/hdl
python3 sim_hdl.py pilot   # timing only (3 gates, output discarded)
python3 sim_hdl.py all     # all pre-registered configs -> hdl_results.json
```

Wall time ≈ 5–6 min per config (500 gates à 10 ms of simulated ring time);
configs run sequentially.
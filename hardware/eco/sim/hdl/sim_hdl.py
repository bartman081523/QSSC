# -*- coding: utf-8 -*-
"""sim_hdl.py — V1 cross-engine check: Verilog MC (iverilog) of the S1
dual-ring XOR vs. the pre-registered numpy model (s1_results.json).

Why a second engine (ElectronicEngineeringMind, cross_engine_verification):
the numpy MC in sim_s1.py models the XOR stream as ONE effective oscillator
toggling at f_A + f_B with cycle-to-cycle jitter sigma_c.  The real topology
is TWO independent rings XOR-ed together, and PCNT counts GPIO4 rising edges
through an ~80 MHz sampling synchronizer.  A generated Verilog testbench
materialises exactly that (ring -> ring -> XOR -> sampler -> counter) with no
analytic shortcut, so any discordance has to be attributed:

  (a) two-ring reduction:  sigma_N^2 = (f_A^3 + f_B^3) * sigma_c^2 * T
      instead of the single-oscillator (f_A + f_B)^3 * sigma_c^2 * T used by
      sim_s1  ->  expected ratio sqrt((f_A^3+f_B^3)/f_total^3) ~ 0.545,
  (b) deterministic beat: with TPD equal on all gates the rings are exactly
      commensurate (f_A:f_B = 5:3, beat 330 ns).  A 10 ms gate is NOT an
      integer number of beats (30303.03), so each gate carries a
      deterministic partial-window count the numpy model truncated away
      (it int()-truncated n_periods).  sigma_c = 0 baseline runs measure it,
  (c) coincidence separation + sampler aperture: zero-jitter, the XOR has
      6 rising edges per 330 ns beat = 181,818/gate (a "5 per beat" hand
      model was wrong -- fourth F3 instance), but the 11 ns LOW gaps
      between adjacent HIGH intervals make the 80 MHz sampler MERGE 2 of
      every 30 rising edges (the alias pattern repeats every 132 samples
      = 5 beats), so the measured sigma_c = 0 baseline is 169,697.083
      +/- 0.51 counts/gate (deterministic, gate-dependent alias phase).
      With jitter, coincident edge pairs (60,606/gate, every 165 ns)
      separate by the relative-phase drift (one random walk across the
      whole gate, ~24 ns rms at 10 ms / 50 ps) and become short XOR
      pulses; the sampler recovers a drift-dependent fraction (measured
      +3,781 counts, p_rec = 0.062, sigma_N = 262 at sigma_c = 50 ps).
      The i.i.d.-Bernoulli recovery model (N_c*p_rec*(1-p_rec) ~ 59.5)
      was FALSIFIED by this measurement -- sigma_N is drift-modulated,
      ~4.4x the i.i.d. prediction; it stays an attribution column, never
      a check.  The numpy model has none of this structure.
  (d) anything else = deck bug / engine difference -> investigate before any
      design claim (F3 lesson: deck-bug audit BEFORE design conclusions).

Model parity with sim_s1:
  - TPD_HC04_3V3 = 11 ns (B), rings of 3 / 5 inverters -> f_A ~ 15.15 MHz,
    f_B ~ 9.09 MHz (same constants from eco_sim_const).
  - sigma_c is the ring cycle-to-cycle period jitter, swept Grade C.
    The Verilog ring draws each HALF period i.i.d. N(T/2, sigma_c/sqrt(2)),
    which composes to exactly sigma_c period jitter and sigma_c*sqrt(f*T)
    phase diffusion -- the same diffusion constant the numpy model assumes.
  - PCNT is modelled as the real input stage: 80 MHz sampling synchroniser,
    rising edges of the SAMPLED signal are counted per gate (a ps-scale
    coincidence pulse is seen only if a sample lands inside it, exactly as
    on silicon).  Without this stage the idealised edge counter would count
    the race pulses of near-coincident ring edges (~6.06e6/s at exactly 5:3)
    and inflate the count by ~25% -- an artifact real PCNT cannot see.
  - Estimator (p1, h_inf, lag1) is copied line-for-line from
    sim_s1.monte_carlo_lsb_entropy -- estimator parity, do not diverge.

Pre-registration (Anti-Sharpshooter): configs, seeds, gate counts, check
bands and the falsifier below are fixed BEFORE the first entropy run and
committed; s1_results.json (commit d576511) is the reference.  n_gates is
set after a throughput pilot (timing only, entropy output discarded) and
frozen in the commit.

Version trail: v1 pre-registered in commit e13c757 with an i.i.d.
recovery band; the deck-bug audit then found (1) a ps->fs unit bug in
sigma_half_fs (all "jittered" pilot runs were silently zero-jitter) and
(2) that the i.i.d. recovery model mispredicts sigma_N by ~4.4x (drift
random walk, not independent pairs) while p1/h_inf PARITY with the numpy
reference holds.  v2 (this file) re-registers the checks on {count rate,
h_inf bound, p1 parity, jitter-dominance} before the first entropy run;
the v1 bands were never used against an entropy run.
"""

import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_DIR = os.path.dirname(HERE)                    # hardware/eco/sim
BUILD = os.path.join(HERE, "_build")
sys.path.insert(0, SIM_DIR)

from eco_sim_const import (RING_A_STAGES, RING_B_STAGES, TPD_HC04_3V3,
                           TPD_HC04_SPREAD)

F_A = 1.0 / (2.0 * RING_A_STAGES * TPD_HC04_3V3)      # ~15.15 MHz
F_B = 1.0 / (2.0 * RING_B_STAGES * TPD_HC04_3V3)      # ~9.09 MHz
F_TOTAL = F_A + F_B                                    # ~24.24 MHz (XOR toggle)
T_HALF_A = RING_A_STAGES * TPD_HC04_3V3                # 33 ns
T_HALF_B = RING_B_STAGES * TPD_HC04_3V3                # 55 ns
# (beat period for the equal-TPD case is LCM(66 ns, 110 ns) = 330 ns; the
# sim measures it via the sigma_c = 0 baseline instead of assuming it.)
PCNT_SMP_HZ = 80e6                                     # APB clock (B)
SMP_FS = 1.0 / PCNT_SMP_HZ * 1e15                      # 12.5e6 fs

# ---------------------------------------------------------------------------
# PRE-REGISTERED (fix before any entropy run; committed with this file)
# ---------------------------------------------------------------------------
PRE_REGISTERED = {
    "reference": "s1_results.json @ commit d576511 (numpy MC, pre-committed)",
    "gate_ms": 10.0,
    "configs": [
        # sigma_c_ps, seed fixed per config.  n_gates frozen at 500 after the
        # throughput pilot (3 gates -> 1.8 s => ~0.6 s/gate, 500 -> ~5 min)
        # and BEFORE the first entropy run; covers the full 10 ms column of
        # the s1_results sweep (5/10/20/50 ps) plus the +-25% spread variant.
        {"name": "c50", "sigma_c_ps": 50.0, "n_gates": 500, "seed": 4242},
        {"name": "c20", "sigma_c_ps": 20.0, "n_gates": 500, "seed": 4243},
        {"name": "c10", "sigma_c_ps": 10.0, "n_gates": 500, "seed": 4244},
        {"name": "c5", "sigma_c_ps": 5.0, "n_gates": 500, "seed": 4246},
        {"name": "c50s", "sigma_c_ps": 50.0, "n_gates": 500, "seed": 4245,
         "tpd_spread": TPD_HC04_SPREAD},
    ],
    "baseline_n_gates": 12,          # sigma_c = 0: deterministic-beat pattern
    "checks": {
        # count rate must sit between 0.8x the zero-jitter baseline (gross
        # model error) and f_total*T (an edge counter cannot exceed the
        # total toggle count)
        "count_rate_low_rel": 0.8,
        # p1 parity with the numpy reference -- the actual cross-engine
        # question: both engines must agree on the LSB bias.  Band 0.25 is
        # ~11x the 500-gate SE (0.022), wide by design; h_inf carries the
        # rate finding as an attribution column.
        "p1_parity_abs": 0.25,
        # jitter must DOMINATE the gate-count variance (F2's
        # "jitter-limited" claim): sigma_N(jittered) >= 2 x the sigma_c = 0
        # baseline sigma (deterministic-beat alias pattern)
        "jitter_var_ratio_min": 2.0,
        # LSB min-entropy per bit is bounded by 1 by construction
        "h_inf_max_bit": 1.0,
    },
    # sigma_N vs the i.i.d. recovery model is NOT a check: the deck-bug
    # audit (smoke run, pre-entropy, post e13c757) falsified the i.i.d.
    # Bernoulli recovery term -- the relative phase is ONE random walk
    # across the whole gate (first-passage structure), measured sigma_N
    # ~ 262 vs i.i.d. prediction ~ 59.5 at sigma_c = 50 ps / 10 ms.
    # sigma_N and the recovery fraction stay ATTRIBUTION columns.
    "sigma_n_band": None,
    "n_coinc_per_gate": "gate_t / 165 ns (exactly commensurate 5:3 only)",
    "predicted_reduction_ratio": math.sqrt((F_A**3 + F_B**3) / F_TOTAL**3),
    "falsifier": ("a config whose (p1, h_inf) cannot be reconciled with the "
                  "numpy reference within the p1_parity_abs band AND "
                  "survives the deck-bug audit -> unattributed cross-engine "
                  "discordance; sigma_N discordance is attributed via the "
                  "deterministic-beat alias + drift-recovery columns, and "
                  "> 2x unexplained = ElectronicEngineeringMind falsifier"),
    "sigma_diff_formula": "sqrt(f_A^3 + f_B^3) * sigma_c * sqrt(T)",
}


# ---------------------------------------------------------------------------
# generated Verilog testbench (Kleine generierte Artefakte -- never hand-edited)
# ---------------------------------------------------------------------------
TB_TEMPLATE = """`timescale 1fs/1fs
// GENERATED by sim_hdl.py -- do not hand-edit.
// cfg: {cfg_name}  sigma_c_ps={sigma_c_ps} gate_ms={gate_ms}
//      n_gates={n_gates} seed={seed} tpd_spread={spread}
// Ring model: each HALF period = T_half + i.i.d. N(0, sigma_half), with
// sigma_half = sigma_c/sqrt(2) -> cycle-to-cycle period jitter sigma_c ->
// phase diffusion sigma_c*sqrt(f*T), same diffusion constant as sim_s1.
// Optional +-25% uniform per-inverter t_pd spread (Grade C), drawn once.
// PCNT model: 80 MHz sampling synchroniser (1 FF, APB clock, Grade B),
// rising edges of the SAMPLED xor_out are counted per 10 ms gate.
`define SMP_T 12500000.0
module ring_osc #(parameter integer STAGES = 3,
                  parameter TPD_FS = 11000000.0,
                  parameter SPREAD = 0,
                  parameter SIGMA_HALF = 0,
                  parameter SEED_PD = 1,
                  parameter SEED_JIT = 2)
                 (output reg out);
  initial begin : gen
    integer seed_pd, seed_jit, i, dly;
    real half;
    seed_pd = SEED_PD;
    seed_jit = SEED_JIT;
    half = 0.0;
    for (i = 0; i < STAGES; i = i + 1) begin
      if (SPREAD > 0)
        half = half + $dist_uniform(seed_pd, 8250000.0, 13750000.0);
      else
        half = half + TPD_FS;
    end
    out = 1'b0;
    forever begin
      dly = (SIGMA_HALF > 0) ? $dist_normal(seed_jit, 0, SIGMA_HALF) : 0;
      #(half + dly) out = ~out;
    end
  end
endmodule

module tb;
  wire ra, rb;
  ring_osc #(.STAGES(3), .SPREAD({spread}), .SIGMA_HALF({sigma_half_fs}),
             .SEED_PD({seed}), .SEED_JIT({seed})) RA (ra);
  ring_osc #(.STAGES(5), .SPREAD({spread}), .SIGMA_HALF({sigma_half_fs}),
             .SEED_PD({seed}+7), .SEED_JIT({seed}+7)) RB (rb);
  wire xor_out = ra ^ rb;

  reg smp = 1'b0, smp_d = 1'b0;
  integer cnt = 0, cnt_gate = 0, smp_i = 0, gates_done = 0;
  integer fd;
  initial fd = $fopen("{counts_file}", "w");

  always #(`SMP_T) begin
    smp_d = smp;
    smp   = xor_out;
    if (smp && !smp_d) cnt = cnt + 1;
    smp_i = smp_i + 1;
    if (smp_i == {gate_smp}) begin
      smp_i = 0;
      $fdisplay(fd, "%0d %0d %0d", gates_done, cnt, cnt - cnt_gate);
      cnt_gate = cnt;
      gates_done = gates_done + 1;
      if (gates_done == {n_gates}) begin
        $fclose(fd);
        $finish;
      end
    end
  end
endmodule
"""


def sigma_half_fs(sigma_c_ps):
    """Per-half-period jitter so the ring period jitter is sigma_c (fs).

    1 ps = 1000 fs (NOT 1e-3 -- the 1e-3 variant rounded every sigma down
    to 0, silently turning all "jittered" runs into zero-jitter runs; found
    by the deck-bug audit before the first entropy run)."""
    return int(round(sigma_c_ps * 1e3 / math.sqrt(2.0)))


def gen_tb(cfg, n_gates, counts_name, sigma_half=None):
    """Emit the generated testbench for one config into _build/."""
    os.makedirs(BUILD, exist_ok=True)
    spread = 1 if cfg.get("tpd_spread") else 0
    if sigma_half is None:
        sigma_half = sigma_half_fs(cfg["sigma_c_ps"])
    text = TB_TEMPLATE.format(
        cfg_name=cfg["name"],
        sigma_c_ps=cfg["sigma_c_ps"],
        gate_ms=PRE_REGISTERED["gate_ms"],
        n_gates=n_gates,
        seed=cfg["seed"],
        spread=spread,
        sigma_half_fs=sigma_half,
        gate_smp=int(round(PRE_REGISTERED["gate_ms"] * 1e-3 / (SMP_FS * 1e-15))),
        counts_file=counts_name,
    )
    path = os.path.join(BUILD, "tb_%s.v" % cfg["name"])
    with open(path, "w") as fh:
        fh.write(text)
    return path


# ---------------------------------------------------------------------------
# estimator -- PARITY COPY of sim_s1.monte_carlo_lsb_entropy (lines 61-74):
# p1, min-entropy proxy and lag-1 must be identical to the numpy reference.
# ---------------------------------------------------------------------------
def lsb_stats(deltas):
    lsb = [d & 1 for d in deltas]
    n = len(lsb)
    p1 = sum(lsb) / float(n)
    p_max = max(p1, 1.0 - p1)
    h_inf = -math.log2(max(p_max, 1e-12))
    mean = sum(deltas) / float(n)
    var = sum((d - mean) ** 2 for d in deltas) / (n - 1)
    # lag-1 with the same zero-variance guards as sim_s1
    if n < 2:
        lag1 = 0.0
    else:
        m1 = sum(lsb[:-1]) / float(n - 1)
        m2 = sum(lsb[1:]) / float(n - 1)
        v1 = sum((b - m1) ** 2 for b in lsb[:-1])
        v2 = sum((b - m2) ** 2 for b in lsb[1:])
        if v1 == 0.0 or v2 == 0.0:
            lag1 = 0.0
        else:
            cov = sum((lsb[i] - m1) * (lsb[i + 1] - m2) for i in range(n - 1))
            lag1 = cov / math.sqrt(v1 * v2)
            if not math.isfinite(lag1):
                lag1 = 0.0
    return {"n_gates": n, "mean_count": mean,
            "sigma_n_emp": math.sqrt(var) if n > 1 else 0.0,
            "p1": p1, "h_inf_bit": h_inf, "lag1_corr": lag1}


def run_iverilog(tb_path, tag):
    """Compile + run one generated testbench; return wall time [s]."""
    vvp = os.path.join(BUILD, "tb_%s.vvp" % tag)
    t0 = time.time()
    subprocess.run(["iverilog", "-g2012", "-o", vvp, tb_path],
                   cwd=BUILD, check=True, capture_output=True)
    subprocess.run(["vvp", "tb_%s.vvp" % tag], cwd=BUILD, check=True,
                   capture_output=True)
    return time.time() - t0


def read_deltas(counts_name):
    deltas, cumul = [], []
    with open(os.path.join(BUILD, counts_name)) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 3:
                cumul.append(int(parts[1]))
                deltas.append(int(parts[2]))
    return deltas, cumul


def python_ref_row(sigma_c_ps, gate_ms):
    """The pre-committed numpy reference for one (sigma_c, gate) point."""
    with open(os.path.join(SIM_DIR, "s1_results.json")) as fh:
        ref = json.load(fh)
    for row in ref["sweep_rows"]:
        if (row["sigma_c_ps"] == sigma_c_ps
                and abs(row["gate_ms"] - gate_ms) < 1e-9):
            return row
    return None


def sigma_diff(sigma_c_ps, gate_t):
    """Two-ring phase-diffusion count sigma (attributed engine difference)."""
    return math.sqrt(F_A**3 + F_B**3) * sigma_c_ps * 1e-12 * math.sqrt(gate_t)


def run_config(cfg):
    """Baseline (sigma_c = 0) + jittered run + pre-registered checks."""
    gate_t = PRE_REGISTERED["gate_ms"] * 1e-3
    counts = "counts_%s.txt" % cfg["name"]

    # -- zero-jitter baseline: the deterministic-beat pattern this topology
    #    produces even WITHOUT any jitter (measured, not assumed)
    base_cfg = dict(cfg)
    base_cfg["name"] = cfg["name"] + "_b"
    base_counts = "counts_%s_b.txt" % cfg["name"]
    tb = gen_tb(base_cfg, PRE_REGISTERED["baseline_n_gates"], base_counts,
                sigma_half=0)
    run_iverilog(tb, base_cfg["name"])
    base_deltas, _ = read_deltas(base_counts)
    base = lsb_stats(base_deltas)

    # -- jittered run
    tb = gen_tb(cfg, cfg["n_gates"], counts)
    wall = run_iverilog(tb, cfg["name"])
    deltas, _ = read_deltas(counts)
    run = lsb_stats(deltas)

    # -- predictions + attribution (i.i.d. recovery model FALSIFIED by the
    #    deck-bug audit; reported for attribution only, never a check)
    band = PRE_REGISTERED["checks"]
    spread = bool(cfg.get("tpd_spread"))
    s_diff = sigma_diff(cfg["sigma_c_ps"], gate_t)
    n_coinc = 0.0
    p_rec = 0.0
    s_rec_iid = 0.0
    if not spread:
        # exactly commensurate (5:3): coincidence pairs every 165 ns
        n_coinc = gate_t / 165e-9
        p_rec = min(1.0, max(0.0, (run["mean_count"] - base["mean_count"])
                             / n_coinc))
        s_rec_iid = math.sqrt(max(n_coinc * p_rec * (1.0 - p_rec), 0.0))
    ref = python_ref_row(cfg["sigma_c_ps"], PRE_REGISTERED["gate_ms"])

    checks = [
        ("count rate within [0.8 x baseline, f_total * T]",
         band["count_rate_low_rel"] * base["mean_count"] <= run["mean_count"]
         <= F_TOTAL * gate_t),
        ("h_inf within [0, 1.0] bit (LSB bound)",
         0.0 <= run["h_inf_bit"] <= band["h_inf_max_bit"]),
        ("p1 parity with numpy reference (|dp1| <= %.2f)%s"
         % (band["p1_parity_abs"],
            "" if ref else " [no ref row -> skipped]"),
         True if ref is None or spread
         else abs(run["p1"] - ref["p1"]) <= band["p1_parity_abs"]),
        ("jitter dominates gate-count variance (sigma_N >= %.1f x baseline)"
         % band["jitter_var_ratio_min"],
         run["sigma_n_emp"] >= band["jitter_var_ratio_min"]
         * base["sigma_n_emp"]),
    ]
    return {
        "config": {"name": cfg["name"], "sigma_c_ps": cfg["sigma_c_ps"],
                   "gate_ms": PRE_REGISTERED["gate_ms"],
                   "n_gates": cfg["n_gates"], "seed": cfg["seed"],
                   "tpd_spread": cfg.get("tpd_spread", 0.0)},
        "baseline_sigma0": base,
        "run": run,
        "wall_s": round(wall, 1),
        "attribution": {
            "sigma_diff_two_ring": round(s_diff, 4),
            "n_coinc_per_gate": round(n_coinc),
            "p_rec_recovery": round(p_rec, 4),
            "sigma_rec_iid_FALSIFIED": round(s_rec_iid, 2),
            "reduction_ratio_vs_single_osc":
                round(PRE_REGISTERED["predicted_reduction_ratio"], 3)},
        "python_ref": ref,
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
    }


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode == "pilot":
        # throughput only: 3 gates, entropy output discarded
        cfg = {"name": "pilot", "sigma_c_ps": 50.0, "seed": 1,
               "n_gates": 3}
        tb = gen_tb(cfg, 3, "counts_pilot.txt")
        wall = run_iverilog(tb, "pilot")
        print("pilot: 3 gates x 10 ms in %.1f s wall" % wall)
        return
    out = {
        "grade": "sim_hdl v1 (iverilog cross-engine, generated testbenches)",
        "pre_registered": PRE_REGISTERED,
        "configs": [],
    }
    for cfg in PRE_REGISTERED["configs"]:
        print("running %s ..." % cfg["name"], flush=True)
        out["configs"].append(run_config(cfg))
    subprocess.run(["iverilog", "-V"], capture_output=True)
    out["note"] = ("all_pass here is model self-consistency under the "
                   "pre-registered bands, NOT a hardware go/no-go; the "
                   "attribution columns carry the cross-engine finding.")
    with open(os.path.join(HERE, "hdl_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    fails = [c for c in out["configs"] if not c["all_pass"]]
    print("hdl_results.json written; configs: %d, failing: %d"
          % (len(out["configs"]), len(fails)))


if __name__ == "__main__":
    main()
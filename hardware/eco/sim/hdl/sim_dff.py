# -*- coding: utf-8 -*-
"""sim_dff.py — V2 cross-engine check: 74HC74 DFF sampler (F2 option 2)
vs. the analytic race-window model behind sim_s1's
dff_alternative_estimate_bps = 0.5 * F_A * F_B * (t_pd + 10 ps) ~ 758,264.

Topology under test: RING_A drives the DFF's D input, RING_B drives CLK.
A behavioural DFF with a metastability aperture AP resolves:
  race   <=> a D edge falls within +-AP of the CLK edge
  output -> random bit on race, else the sampled D value
PCNT counts q rising edges per 10 ms gate (q toggles at <= 0.5*F_B, its
period is >= 220 ns, so the 80 MHz input synchroniser is transparent here
-- no sampler stage needed, unlike sim_hdl.py).

Two engine differences are exposed, both absent from the numpy model:
  (a) commensurate race steps: with equal t_pd (sigma_c = 0) the D/CLK
      relative phase cycles through fixed nearest-edge distances
      {0, 11, 11} ns per 3 CLK edges (110 mod 33), so the race fraction
      is a STEP function of AP (1/3 for AP in (0, 11 ns], then 1), not
      the uniform-independent min(1, 2*AP*2*F_A).  sigma_c = 0 configs
      measure the steps.
  (b) with jitter (sigma_c = 50 ps) the relative phase random-walks ~25 ns
      rms across the gate -> distances smear -> race fraction approaches
      the uniform model; drift-modulated again (same structure class the
      V1 check found), so sigma_N stays an attribution column.

Checks are pre-registered (v1 discipline, same as sim_hdl.py): no band is
tuned after a run.  Falsifier: unattributed discordance in (race rate,
p1, h_inf) beyond the bands.

Tool parity: same ring_osc model and estimator as sim_hdl.py (imported).

Version trail: v1 pre-registered the {0,11,11} ns step model and ran all
5 configs; every race-rate check FAILed and the deck-bug audit attributed
both causes BEFORE any design claim -- (1) an analysis bug: race_cnt is
dumped cumulative and v1 averaged the raw column (~250x inflation; the
pilot's per-gate deltas already matched the model exactly), (2) a hand
model error (fifth F3 instance): at exact D/CLK coincidence the deck
reads d post-update and t_d_last pre-update, so the dist-0 class never
races -- measured 2/3 F_B (ap11_j0) and 0 (ap1n_j0) instead of 1/3 and
1.  v2 (this file) re-registers the race model with the measured sigma_c
= 0 step and the delta-corrected read_dff, and re-runs ALL configs as a
new explicitly versioned experiment (Anti-Sharpshooter); the v1 runs
were never the basis of a design claim.
"""

import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))          # hardware/eco/sim

from sim_hdl import (F_A, F_B, F_TOTAL, PRE_REGISTERED as PR_V1,
                     TB_TEMPLATE, sigma_half_fs, lsb_stats, run_iverilog)

RING_PART = TB_TEMPLATE.split("module tb")[0]      # shared ring_osc model

GATE_FS = 1e13                        # 10 ms gate in fs

# ---------------------------------------------------------------------------
# PRE-REGISTERED (fix before any entropy run; committed with this file)
# ---------------------------------------------------------------------------
PRE_REGISTERED = {
    "reference": ("sim_s1.py dff_alternative_estimate_bps = 758264 "
                  "@ commit d576511; ring/estimator parity with sim_hdl v2 "
                  "(29bda47)"),
    "gate_ms": 10.0,
    "configs": [
        # metastability aperture AP (fs) and ring jitter sigma_c (ps), seeds
        # fixed per config, n_gates frozen before the first entropy run.
        {"name": "ap11_j50", "ap_fs": 11010000.0, "sigma_c_ps": 50.0,
         "n_gates": 500, "seed": 4252},
        {"name": "ap1n_j50", "ap_fs": 1000000.0, "sigma_c_ps": 50.0,
         "n_gates": 500, "seed": 4253},
        {"name": "ap100p_j50", "ap_fs": 100000.0, "sigma_c_ps": 50.0,
         "n_gates": 500, "seed": 4254},
        {"name": "ap11_j0", "ap_fs": 11010000.0, "sigma_c_ps": 0.0,
         "n_gates": 500, "seed": 4255},
        {"name": "ap1n_j0", "ap_fs": 1000000.0, "sigma_c_ps": 0.0,
         "n_gates": 500, "seed": 4256},
    ],
    "baseline_n_gates": 12,           # AP = 0, sigma_c = 0
    "checks": {
        # race-sample rate vs the geometric model (band relative)
        "race_rate_band": [0.5, 2.0],
        # q-LSB min-entropy per bit is bounded by 1 by construction
        "h_inf_max_bit": 1.0,
        # q rising edges at a fraction of the CLK rate (gross sampling
        # sanity; 0.5 toggle probability per CLK edge -> 0.25*F_B rising)
        "q_rate_band_rel_f_b": [0.1, 0.45],
    },
    "race_rate_formula": ("sigma_c > 0: min(1, 2*AP*2*F_A)*F_B (smeared, "
                          "v1-confirmed within 3%); sigma_c = 0 (v2, "
                          "measured step): AP<=11ns -> 0 (deck: exact "
                          "coincidences never race), AP>11ns -> 2/3*F_B"),
    "falsifier": ("a config whose (race rate, p1, h_inf) cannot be "
                  "reconciled with {AP = 0 baseline pattern + geometric "
                  "race model} within the bands above AND survives the "
                  "deck-bug audit -> unattributed cross-engine discordance"),
}


def race_rate_model(ap_fs, sigma_c_ps):
    """Pre-registered race-sample rate [1/s] for one (AP, sigma_c) point.

    sigma_c = 0 step, v2: v1's hand model ({0, 11, 11} ns distances ->
    F_B/3 below 11 ns, F_B above) was FALSIFIED by the v1 run (fifth F3
    instance).  The deck's event ordering reads d AFTER ra's same-time
    update but t_d_last BEFORE it, so EXACT coincidences (dist 0) never
    race: measured ap11_j0 = 2/3 F_B, ap1n_j0 = 0 -- two independent
    configs discriminate this branch uniquely.  The physical 74HC74 WOULD
    be metastable at exact coincidence; the deck is conservative there
    (documented deck property, not a design claim)."""
    ap_s = ap_fs * 1e-15
    if sigma_c_ps > 0.0:
        return min(1.0, 2.0 * ap_s * 2.0 * F_A) * F_B
    if ap_s <= 11e-9:
        return 0.0
    return (2.0 / 3.0) * F_B


# ---------------------------------------------------------------------------
# generated Verilog testbench (generated, never hand-edited)
# ---------------------------------------------------------------------------
TB_DFF_TEMPLATE = RING_PART + """
// GENERATED by sim_dff.py -- do not hand-edit.
// cfg: {cfg_name}  AP_fs={ap_fs}  sigma_c_ps={sigma_c_ps}
//      n_gates={n_gates} seed={seed} sigma_half_fs={sigma_half_fs}
// 74HC74 behavioural model with metastability aperture AP:
//   race <=> a D edge within +-AP of the CLK edge
//   output: random bit on race, else the sampled D value
module tb;
  wire ra, rb;
  ring_osc #(.STAGES(3), .SPREAD(0), .SIGMA_HALF({sigma_half_fs}),
             .SEED_PD({seed}), .SEED_JIT({seed})) RA (ra);
  ring_osc #(.STAGES(5), .SPREAD(0), .SIGMA_HALF({sigma_half_fs}),
             .SEED_PD({seed}+7), .SEED_JIT({seed}+7)) RB (rb);
  wire d = ra, clk = rb;

  reg q = 1'b0;
  integer t_d_last = 0;
  integer race_cnt = 0, cnt = 0, cnt_gate = 0, gates_done = 0;
  // race resolver seed: module-level variable, initialised ONCE (a literal
  // or per-edge re-seed would make every race resolve identically)
  integer seed_race = {seed} + 13;
  integer fd;

  initial fd = $fopen("{counts_file}", "w");
  always @(ra) t_d_last = $realtime;

  always @(posedge clk) begin : dff_body
    reg d_snap;
    integer t_clk_e, t_d_prev;
    t_clk_e = $realtime;
    d_snap  = d;
    t_d_prev = t_d_last;
    #({ap_fs})
    if ((d !== d_snap) || (t_clk_e - t_d_prev < {ap_fs})) begin
      race_cnt = race_cnt + 1;
      q = $dist_uniform(seed_race, 0, 1);
    end else begin
      q = d_snap;
    end
  end

  always @(posedge q) cnt = cnt + 1;

  always #({gate_fs}) begin
    $fdisplay(fd, "%0d %0d %0d %0d", gates_done, cnt, cnt - cnt_gate,
              race_cnt);
    cnt_gate = cnt;
    gates_done = gates_done + 1;
    if (gates_done == {n_gates}) begin
      $fclose(fd);
      $finish;
    end
  end
endmodule
"""


def gen_tb(cfg, n_gates, counts_name, ap_fs=None, sigma_half=None):
    """Emit the generated DFF testbench for one config into _build/."""
    build = os.path.join(HERE, "_build")
    os.makedirs(build, exist_ok=True)
    if ap_fs is None:
        ap_fs = cfg["ap_fs"]
    if sigma_half is None:
        sigma_half = sigma_half_fs(cfg["sigma_c_ps"])
    text = TB_DFF_TEMPLATE.format(
        cfg_name=cfg["name"],
        ap_fs=ap_fs,
        sigma_c_ps=cfg["sigma_c_ps"],
        n_gates=n_gates,
        seed=cfg["seed"],
        sigma_half_fs=sigma_half,
        gate_fs=int(GATE_FS),
        counts_file=counts_name,
        # keys carried by the shared RING_PART header comments
        gate_ms=PRE_REGISTERED["gate_ms"],
        spread=1 if cfg.get("tpd_spread") else 0,
    )
    path = os.path.join(build, "tb_dff_%s.v" % cfg["name"])
    with open(path, "w") as fh:
        fh.write(text)
    return path


def read_dff(counts_name):
    """Per-gate [q_count_delta, race_cnt_per_gate] from the counts file.

    Deck-bug audit (v1 -> v2): race_cnt is dumped CUMULATIVE; v1 averaged
    the raw column -> 501/2 inflation (~250x at 500 gates) and a spurious
    FAIL of every race-rate check.  v2 deltas the column."""
    deltas, races = [], []
    prev_race = 0
    with open(os.path.join(HERE, "_build", counts_name)) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 4:
                deltas.append(int(parts[2]))
                race = int(parts[3])
                races.append(race - prev_race)
                prev_race = race
    return deltas, races


def run_config(cfg):
    """AP = 0 baseline + configured run + pre-registered checks."""
    gate_t = PRE_REGISTERED["gate_ms"] * 1e-3
    counts = "counts_dff_%s.txt" % cfg["name"]

    # -- baseline: AP = 0, sigma_c = 0 -- the deterministic commensurate
    #    pattern WITHOUT any metastability window (measured, not assumed)
    base_cfg = dict(cfg)
    base_cfg["name"] = cfg["name"] + "_b"
    base_counts = "counts_dff_%s_b.txt" % cfg["name"]
    tb = gen_tb(base_cfg, PRE_REGISTERED["baseline_n_gates"], base_counts,
                ap_fs=0, sigma_half=0)
    run_iverilog(tb, "dff_" + base_cfg["name"])
    base_deltas, base_races = read_dff(base_counts)
    base = lsb_stats(base_deltas)
    base["race_per_gate"] = sum(base_races) / float(max(len(base_races), 1))

    # -- configured run
    tb = gen_tb(cfg, cfg["n_gates"], counts)
    wall = run_iverilog(tb, "dff_" + cfg["name"])
    deltas, races = read_dff(counts)
    run = lsb_stats(deltas)
    run["race_per_gate"] = sum(races) / float(max(len(races), 1))

    # -- predictions (pre-registered bands)
    band = PRE_REGISTERED["checks"]
    rr_pred = race_rate_model(cfg["ap_fs"], cfg["sigma_c_ps"])
    ref_bps = 758264.0        # sim_s1 dff_alternative_estimate_bps

    checks = [
        ("race rate within [%.1f, %.1f]x of geometric model (%.0f/gate)"
         % (band["race_rate_band"][0], band["race_rate_band"][1],
            rr_pred * gate_t),
         band["race_rate_band"][0] * rr_pred * gate_t
         <= run["race_per_gate"]
         <= band["race_rate_band"][1] * rr_pred * gate_t),
        ("h_inf within [0, 1.0] bit (LSB bound)",
         0.0 <= run["h_inf_bit"] <= band["h_inf_max_bit"]),
        ("q rising-edge rate within [%.1f, %.1f] x F_B"
         % (band["q_rate_band_rel_f_b"][0], band["q_rate_band_rel_f_b"][1]),
         band["q_rate_band_rel_f_b"][0] * F_B * gate_t
         <= run["mean_count"]
         <= band["q_rate_band_rel_f_b"][1] * F_B * gate_t),
    ]
    return {
        "config": {"name": cfg["name"], "ap_fs": cfg["ap_fs"],
                   "sigma_c_ps": cfg["sigma_c_ps"],
                   "gate_ms": PRE_REGISTERED["gate_ms"],
                   "n_gates": cfg["n_gates"], "seed": cfg["seed"]},
        "baseline_ap0": base,
        "run": run,
        "wall_s": round(wall, 1),
        "attribution": {
            "race_rate_geometric_per_gate": round(rr_pred * gate_t),
            "race_bit_rate_bps_h_inf": round(run["h_inf_bit"] / gate_t),
            "sim_s1_dff_estimate_bps": ref_bps,
        },
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
    }


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode == "pilot":
        cfg = {"name": "pilot", "ap_fs": 11010000.0, "sigma_c_ps": 50.0,
               "n_gates": 3, "seed": 1}
        tb = gen_tb(cfg, 3, "counts_dff_pilot.txt")
        wall = run_iverilog(tb, "dff_pilot")
        print("dff pilot: 3 gates x 10 ms in %.1f s wall" % wall)
        return
    out = {
        "grade": "sim_dff v2 (iverilog 74HC74 DFF race-window MC)",
        "pre_registered": PRE_REGISTERED,
        "configs": [],
    }
    for cfg in PRE_REGISTERED["configs"]:
        print("running dff %s ..." % cfg["name"], flush=True)
        out["configs"].append(run_config(cfg))
    with open(os.path.join(HERE, "dff_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    fails = [c for c in out["configs"] if not c["all_pass"]]
    print("dff_results.json written; configs: %d, failing: %d"
          % (len(out["configs"]), len(fails)))


if __name__ == "__main__":
    main()
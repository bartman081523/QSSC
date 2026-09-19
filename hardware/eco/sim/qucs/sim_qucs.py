# -*- coding: utf-8 -*-
"""sim_qucs.py — V3 cross-engine check: qucsator_rf (Qucs-S) charge pump
vs. the pre-committed ngspice reference (pump_results.json).

Topology mirror of sim_pump.py's DECK: VCLK -> RG 50 -> C17 -> M1, D3 from
the 3V3 rail, D2 into VPUMP, C19/C18 reservoir, R8 1k -> ZN -> BZX55C5V1.
Same diode model strings (eco_sim_const), same measures, same checks --
only the ENGINE changes (ElectronicEngineeringMind cross_engine_verification,
analog leg: >= 2 SPICE-family engines).

Engine-difference ledger (measured on qucsator_rf 1.0.7 / Qucs-S 26.1.1,
probes _probe3.._probe13 in _build/, all pre-entropy):
  (a) Vrect semantics: period = TH + TL; Tr/Tf are INSIDE TH/TL (measured
      on _probe6).  Mapping to ngspice PULSE(0 3.3 TD TR TF PW PER):
      TH = TR + PW, TL = PER - TH, Tr = TR, Tf = TF -> identical plateau.
  (b) Diode netlist order is (cathode, anode) -- measured on _probe13a/b
      (n2->gnd blocks, gnd->n2 conducts).  qucsconv's node swap is there-
      fore CORRECT (format difference, not a bug); the two REAL qucsconv
      defects remain: PWL -> Vdc U="0" (rail killed) and its PULSE->Vrect
      TH/TL accounting.  qucsconv is NOT used; the netlist is generated.
      Deck-bug audit (caught by the first pilot, before any entropy run):
      the v1 template wrote D2 as (d2a, vpump) = REVERSED -- the pump
      never charged C19 (vp_ss = 0.0001 V, vc17 = -3.16 V from a D3-only
      charge balance, then nothing conducts).  Fixed to (vpump, d2a).
  (c) Diode requires Is/N/Rs/Cj0/M/Vj (+Bv/Ibv for the zener) explicitly;
      M = 0.5 / Vj = 0.7 are the SPICE defaults, filled explicitly.
  (d) .TR Start > 0 starts the integration AT Start with the DC operating
      point as initial condition (measured _probe7: 1k x 1u @ Start=3m
      reads the DC solution 1.0000 V, not the transient 0.95 V).  Capacitor
      "V" properties override the DC-OP (_probe10/11) -> steady-state
      bootstrap is possible: pass A settles from zero ICs, pass B starts
      at the measured equilibrium.
  (e) rail substitution: qucsator has no PWL source (binary strings: only
      Vexp/Vpulse/Vrect) -> the ngspice 1 ms rail ramp becomes DC 3.3 V.
      Steady-state measures only; the turn-on peak is outside every window
      and pass A re-settles the pump itself.
  (f) source-current sign convention matches ngspice (positive = into the
      source's first node), measured on _probe13b.
  (g) `//' comments are invalid in qucsator netlists, `#' works (_probe14).
  (h) solver: qucsator's default trapezoidal integrator aborts this deck
      with "Jacobian singular" (t = 16.6 us as-drawn, t = 236 us with a
      soft-start rail ramp; Method = Gear alone also aborts).  Setting
      relaxTSR = "yes" (relaxed trapezoidal slope ratio, a solver option
      only -- no circuit change) completes the full 2 ms settle run.
      ngspice needs no equivalent because its own damped-Newton/trap
      handling survives the same switching crises.
  (i) on the FIXED deck relaxTSR is the only surviving solver: trap,
      Method = Gear, relaxTSRH and relaxTSRL all abort with
      "Jacobian singular at t = 3.035e-04" (the 2 ms regime, where vpump
      crosses the zener knee).  vntol 1 mV / 10 mV, MaxStep 2n and
      MaxIter 50/200 are inert or slower (measured: 4 ms in 709 s vs
      733 s default vs > 660 s vntol).  relaxTSR + Method = Gear is
      byte-identical to relaxTSR (Gear is ignored when relaxTSR is set).
  (j) wall-cost mechanism (e2/e3 battery): hard vs DC-parity soft edges
      (Tr = Tf = 20n) have IDENTICAL rejection counts (2,220,651 / 4 ms)
      but 32x fewer non-convergences (2,869 vs 93,482) and 5.6x less
      wall (127 s vs 709 s) -> the wall cost is the non-convergence
      restarts in the zener regime, not the saved grid (the 300 ns grid
      is output-only) and not the edge slew alone.  Soft edges are
      nevertheless REJECTED for pass A: they shift the settle trajectory
      by -0.4 V at 4 ms (peak-detector charge per cycle is
      waveform-sensitive) -- a physics change masquerading as a solver
      choice.  No qucsator knob left -> configs run concurrently instead.
  (k) qucsator buffers .dat output and writes it only at completion
      (killed runs leave no dat); .TR Points sets the saved grid exactly
      (no interpolation rows added); read_dat on a 78 MB dat ~ 1.3 s.
      v1's implicit 10 ns saved grid (Points = stop/10 ns) wrote
      78-312 MB dats for nothing -- pass A measures are window means.
  (l) runtime-guard amendment, applied before any successful v3 run: the
      v3 default subprocess timeout of 1800 s killed the pre-registered
      12 ms pass A at 30 min (measured calibration 709 s wall @ 4 ms
      hard-edge -> ~44 s/ms^2 quadratic -> ~6.4 ks expected at 12 ms),
      before any dat existed.  pass A now passes
      timeout = max(1800 s, 90 s/ms^2 * stop^2) (2x margin over the
      quadratic calibration; 24 ms extension -> ~14.4 h guard).
  (m) pass-B guard amendment, applied before any successful v3 pass B:
      probes on the pass-B window (100 us @ 5 ns grid took 3114 s,
      avg time-step 0.567 ns, 593,507 non-convergences -> ~5.2 ms per
      restart) show the cost is the non-convergence density of the
      C17-relaxation transient, NOT the output grid (the 0.5 ns vs 5 ns
      grid changes nothing in solver steps -- output-only).  The v3
      default 1800 s timeout killed the pilot pass B just short of its
      ~3.1 ks completion.  pass B timeout is now 9600 s (3x margin).
      Grid, window and measures stay exactly as pre-registered.
  (n) probe Y (pass-B window shortened to 10 us, Start=4.99m) ran 5.9 h
      and was killed with no dat: its warning trace spans t = 2.2e-7 to
      t = 3.607e-3, i.e. qucsator integrated from ~0 -- Start positions
      the DC-OP but the integration still runs 0->Stop (refines (d)).
      The registered pass B (Start=4.9m) therefore re-develops ~5 ms of
      transient from the pass-A-seeded OP before its measurement window;
      the window measures the re-reached attractor (validated: iz ratio
      0.993-1.012 vs ngspice across all 7 configs).  Y cost 7x the
      full-res pass B wall before the kill; do not casually perturb
      pass-B Start.  Recorded AFTER the 7-config results (observation
      on a scratch probe, no deck or check change).

Method (per config, no ngspice-derived numbers anywhere in the deck;
v3 after the v2 pilot over-provisioned the settle (analytic tau 10 ms vs
measured tau_env ~ 1.9 ms), re-registered before any entropy run --
Anti-Sharpshooter):
  pass A  settle run from zero ICs, stop = 12 ms (measured envelope
          tau_env ~ 1.9-2.1 ms from the pilot's 4 ms hard-edge run;
          derivation in settle["derivation"]: the vp_avg 0.15 V band
          needs the pass A IC error <= 0.05 V because pass B's 100 us
          window inherits it nearly undecayed, hence the 2 mV drift
          gate; drift(12 ms) ~ 0.55 mV predicted).  Saved on a 300 ns
          grid (pass A measures are window means, not edge shapes).
          Stationarity gate |mean(vpump, last 100 us) - mean(vpump,
          prior 100 us)| < 2 mV; else stop doubles once to 24 ms
          (max_extensions = 1).  Provides vp_ss as the pass B C19/C18
          initial condition.  Configs run concurrently in `all` mode
          (v3: 7 qucsator processes, one per config).
  pass B  fine window: Start = 4.9 ms, Stop = 5 ms, 0.5 ns grid, C17
          initial condition 0 -- the first 50 us absorb the C17
          relaxation (tau = RG*C17 = 5 us; the v1 pass A phase-aligned
          C17-bias extraction was redundant with this and phase-biased
          on the coarse pass A grid, dropped in v2); measures over the
          LAST 50 us (t >= 4.95 ms), the same window as the ngspice
          reference rows.

Checks (pre-registered, against the ngspice reference row): vp_avg within
0.15 V, iz_avg within [0.5, 2.0]x, vp_pp < 50 mV, m1_min > 2.9 V, peak
currents < 25 mA.  Falsifier: unattributed discordance beyond these bands
that survives the deck-bug audit.

Tool: qucsator_rf (Qucs-S AppImage, no Docker).  Resolve via the QUCSATOR
environment variable or PATH; no private paths are committed.
"""

import json
import multiprocessing as mp
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SIM_DIR = os.path.dirname(HERE)                    # hardware/eco/sim
BUILD = os.path.join(HERE, "_build")
sys.path.insert(0, SIM_DIR)

from eco_sim_const import (BAT54_MODEL, BZX55C5V1_MODEL, HC04_R_OUT,
                           RING_B_STAGES, TPD_HC04_3V3)
from sim_pump import run_one as ngspice_run_one

QUCSATOR = os.environ.get("QUCSATOR", "qucsator_rf")

C19_F = 10e-6
C18_F = 100e-9
R8_OHM = 1e3                       # R8 = 1k (zener bleed, sim_pump DECK)


def ring_b_mhz():
    return 1.0 / (2 * RING_B_STAGES * TPD_HC04_3V3) / 1e6   # ~9.09


# ---------------------------------------------------------------------------
# PRE-REGISTERED (fix before any run; committed with this file)
# ---------------------------------------------------------------------------
PRE_REGISTERED = {
    "reference": ("pump_results.json @ commit d576511 (ngspice, "
                  "pre-committed) + ngspice 50 ms settled re-runs written "
                  "by this driver as ngspice_ref_50ms (same engine, "
                  "same deck, longer settle -- NOT a band change)"),
    "engine": "qucsator_rf 1.0.7 (Qucs-S 26.1.1 AppImage, no Docker)",
    "configs": [
        # identical grid to sim_pump.main(): 3 as-drawn rows + C17 sweep
        {"name": "f5_c100n", "f_mhz": 5.0, "c17": "100n", "as_drawn": True},
        {"name": "f9p09_c100n", "f_mhz": 9.09, "c17": "100n",
         "as_drawn": True},
        {"name": "f12p5_c100n", "f_mhz": 12.5, "c17": "100n",
         "as_drawn": True},
        {"name": "f9p09_c10n", "f_mhz": 9.09, "c17": "10n"},
        {"name": "f9p09_c1n", "f_mhz": 9.09, "c17": "1n"},
        {"name": "f9p09_c470p", "f_mhz": 9.09, "c17": "470p"},
        {"name": "f9p09_c220p", "f_mhz": 9.09, "c17": "220p"},
    ],
    "checks": {
        "vp_avg_abs_v": 0.15,        # vs ngspice reference row (~2.5 %)
        "iz_ratio_band": [0.5, 2.0],  # vs ngspice reference row
        "vp_pp_max_v": 0.050,
        "m1_min_min_v": 2.9,
        "peak_max_a": 0.025,
    },
    "settle": {
        "stop_ms": 12.0,
        "max_extensions": 1,           # one doubling to 24 ms if gate fails
        "stationarity_gate_v": 2e-3,   # |d(mean vpump)| between two 100 us
        "pass_a_grid_s": 300e-9,       # pass A saved grid: window means
        "derivation": ("pass B (100 us window) inherits the pass A IC "
                       "error: in-window decay factor 1 - e^(-50us/tau) "
                       "= 0.026 at tau ~ 1.9 ms, so vp_avg bias ~ 0.99*delta; "
                       "the vp_avg band 0.15 V then needs delta_IC <= 0.05 V "
                       "(3x margin), i.e. drift gate 2 mV over 100 us "
                       "(drift = delta*100us/tau -> delta ~ 0.038 V). "
                       "drift(12 ms) = 27.5 mV * e^(-(12-4)/1.9) ~ 0.55 mV."),
        "version": ("v3 (pilot-measured, re-registered before any entropy "
                    "run: v2's analytic tau = max(C19/(f*C17), R8*C19) = "
                    "10 ms over-provisioned 5x -- the measured envelope "
                    "tau_env ~ 1.9-2.1 ms (m_mi200.dat, 4 ms hard-edge run) "
                    "sets stop 12 ms; 60 ms extrapolated to ~44 h wall, "
                    "impossible. Soft DC-parity edges (Tr=Tf=20n, 5.6x "
                    "faster: non-conv 2869 vs 93482) shift the settle "
                    "trajectory by -0.4 V at 4 ms -> REJECTED for pass A "
                    "(waveform is a physics change, not a solver choice). "
                    "vntol/MaxIter/MaxStep/Method=Gear: inert or slower. "
                    "trap/Gear/relaxTSRH/relaxTSRL all abort with Jacobian "
                    "singular at t=3.035e-4; only relaxTSR survives. "
                    "Wall cost ~ non-convergence events, not grid size: "
                    "300 ns saved grid is output-only, identical physics)"),
    },
    "pass_b": {"start_ms": 4.9, "stop_ms": 5.0, "points": 200001,
               "meas_from_ms": 4.95, "step_ns": 0.5},
    "falsifier": ("a config whose (vp_avg, iz_avg, vp_pp, m1_min, peaks) "
                  "cannot be reconciled with the ngspice reference row "
                  "within the bands above AND survives the deck-bug audit "
                  "-> unattributed cross-engine discordance"),
}


# ---------------------------------------------------------------------------
# SPICE model string -> qucs Diode properties (all required: Cj0, M, Vj)
# ---------------------------------------------------------------------------
def spice_to_qucs_diode(model_str):
    """Convert 'IS=.. N=.. RS=.. CJO=.. M=.. BV=.. IBV=..' to qucs props."""
    keymap = {"IS": "Is", "N": "N", "RS": "Rs", "CJO": "Cj0", "M": "M",
              "BV": "Bv", "IBV": "Ibv"}
    out = []
    for tok in model_str.split():
        key, _, val = tok.partition("=")
        if not val:
            raise ValueError("bad model token %r" % tok)
        out.append('%s="%s"' % (keymap[key.upper()], val))
    if not any(t.startswith("M=") for t in out):
        out.append('M="0.5"')       # SPICE M default, qucsator requires it
    out.append('Vj="0.7"')          # SPICE VJ default, qucsator requires it
    return " ".join(out)


# ---------------------------------------------------------------------------
# generated qucs netlist (generated, never hand-edited)
# ---------------------------------------------------------------------------
NETLIST_TEMPLATE = """# GENERATED by sim_qucs.py -- do not hand-edit.
# cfg: {cfg_name}  pass={pass_name}  f={f_mhz} MHz  C17={c17}
# Mirror of sim_pump.py DECK (ngspice).  Documented deck differences:
# rail DC 3.3 V (no PWL in qucsator; ngspice 1 ms ramp is settle-only),
# Vrect with P = TH+TL and Tr/Tf inside TH/TL (measured _probe6),
# Diode (cathode, anode) node order (measured _probe13),
# relaxTSR = yes (qucsator solver option, ledger (h)).
Vrect:VCLK clk gnd U="3.3" TH="{th_ns}n" TL="{tl_ns}n" Tr="8n" Tf="8n"
R:RG clk c17a R="{rg}"
C:C17 c17a m1 C="{c17}" V="{vc17}"
Vdc:V3P3 v3p3 gnd U="3.3"
Vdc:VD3 v3p3 d3a U="0"
Diode:D3 m1 d3a {d_bat54}
Vdc:VD2 m1 d2a U="0"
Diode:D2 vpump d2a {d_bat54}
C:C19 vpump gnd C="10u" V="{vp19}"
C:C18 vpump gnd C="100n" V="{vp18}"
R:R8 vpump zn R="1k"
Diode:D1 zn gnd {d_zener}
.TR:TR1 relaxTSR="yes" Type="lin" Start="{start_ms}m" Stop="{stop_ms}m" Points="{points}"
"""


def gen_netlist(cfg, pass_name, vc17, vp19, vp18, stop_ms, points,
                start_ms=0.0):
    """Emit one qucs netlist for one config/pass into _build/."""
    os.makedirs(BUILD, exist_ok=True)
    per_ns = 1e9 / (cfg["f_mhz"] * 1e6)
    th_ns = 8.0 + per_ns / 2.0        # TR + PW (PW = per/2, TR = TF = 8 ns)
    tl_ns = per_ns - th_ns
    text = NETLIST_TEMPLATE.format(
        cfg_name=cfg["name"], pass_name=pass_name,
        f_mhz=cfg["f_mhz"], c17=cfg["c17"],
        th_ns=round(th_ns, 6), tl_ns=round(tl_ns, 6),
        rg=HC04_R_OUT, vc17=vc17, vp19=vp19, vp18=vp18,
        d_bat54=spice_to_qucs_diode(BAT54_MODEL),
        d_zener=spice_to_qucs_diode(BZX55C5V1_MODEL),
        start_ms=start_ms, stop_ms=stop_ms, points=points,
    )
    path = os.path.join(BUILD, "pump_%s_%s.net" % (cfg["name"], pass_name))
    with open(path, "w") as fh:
        fh.write(text)
    return path


def run_qucsator(net_path, timeout_s=1800):
    """Run qucsator_rf on one netlist; return (wall_s, stderr_tail)."""
    out_path = net_path.replace(".net", ".dat")
    t0 = time.time()
    proc = subprocess.run(
        [QUCSATOR, "-i", net_path, "-o", out_path],
        cwd=BUILD, capture_output=True, text=True, timeout=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError("qucsator failed on %s (rc=%d): %s"
                           % (os.path.basename(net_path), proc.returncode,
                              (proc.stderr or "")[-2000:]))
    return time.time() - t0, (proc.stderr or "")[-2000:]


# ---------------------------------------------------------------------------
# qucs dataset parser -- structural (<indep>/<dep> blocks, values on
# continuation lines); one value per signal per time point
# ---------------------------------------------------------------------------
def read_dat(dat_name):
    """-> (times[s], {signal: [values]}) from a qucsator .dat file."""
    blocks = {}
    kind = None
    with open(os.path.join(BUILD, dat_name)) as fh:
        for line in fh:
            if line.startswith("<indep"):
                kind = "indep:" + line.split()[1]
                blocks[kind] = []
            elif line.startswith("<dep"):
                kind = line[5:].split()[0]
                blocks[kind] = []
            elif line.startswith("</"):
                kind = None
            elif kind is not None and line.strip().startswith(("+", "-")):
                blocks[kind].append(float(line))
    times = blocks.pop("indep:time", None)
    if times is None:
        raise RuntimeError("no <indep time> block in " + dat_name)
    return times, blocks


def parse_c17(c17_str):
    """'100n' -> 1e-7, '470p' -> 4.7e-10 (suffixed capacitor literal)."""
    m = re.fullmatch(r"([0-9.]+)([npuf]?)", c17_str)
    if not m:
        raise ValueError("bad C17 literal %r" % c17_str)
    mult = {"": 1.0, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6}
    return float(m.group(1)) * mult[m.group(2)]


# ---------------------------------------------------------------------------
# measures -- mirror of sim_pump.py's ngspice .meas block, computed in
# numpy over the saved window (qucsator has no .meas)
# ---------------------------------------------------------------------------
def measures(times, sig, t_from):
    """The 8 sim_pump measures over [t_from, end] + iz_avg."""
    idx = [i for i, t in enumerate(times) if t >= t_from - 1e-15]
    if len(idx) < 1000:
        raise RuntimeError("measures window too small (%d points)"
                           % len(idx))
    vp = [sig["vpump.Vt"][i] for i in idx]
    vz = [sig["zn.Vt"][i] for i in idx]
    m1 = [sig["m1.Vt"][i] for i in idx]
    m = {
        "vp_avg": sum(vp) / len(vp),
        "vp_pp": max(vp) - min(vp),
        "vz_avg": sum(vz) / len(vz),
        "m1_min": min(m1),
        "m1_max": max(m1),
        "id2_pk": max(sig["VD2.It"][i] for i in idx),
        "id3_pk": max(sig["VD3.It"][i] for i in idx),
        "iclk_pk": max(sig["VCLK.It"][i] for i in idx),
    }
    m["iz_avg"] = (m["vp_avg"] - m["vz_avg"]) / 1e3   # R8 = 1k (sim_pump)
    return m


# ---------------------------------------------------------------------------
# pass A (settle) / pass B (fine window)
# ---------------------------------------------------------------------------
def pass_a(cfg):
    """Settle from zero ICs; return vp_ss state for pass B + gate info.

    stop is pre-registered at 12 ms (v3: measured tau_env ~ 1.9 ms, see
    settle["derivation"]) and doubles once to 24 ms if the gate fails.
    If the gate still fails, the row is flagged settle_unconverged and
    proceeds (attribution, not silence)."""
    settle = PRE_REGISTERED["settle"]
    tau_pump = C19_F / (cfg["f_mhz"] * 1e6 * parse_c17(cfg["c17"]))
    tau_zener = R8_OHM * C19_F
    stop = settle["stop_ms"]
    gate_v = settle["stationarity_gate_v"]
    wall_total, drift, converged = 0.0, float("nan"), False
    times = sig = None
    for k in range(settle["max_extensions"] + 1):
        points = int(round(stop * 1e-3 / settle["pass_a_grid_s"]))
        net = gen_netlist(cfg, "a%d" % k, 0.0, 0.0, 0.0, stop, points)
        # anti-hang guard scaled to the measured calibration (709 s wall for
        # 4 ms hard-edge -> ~44 s/ms^2 quadratic, 2x margin); the v3 default
        # of 1800 s killed the 12 ms pass A at 30 min before any dat existed
        wall, err = run_qucsator(
            net, timeout_s=max(1800, int(90.0 * stop * stop)))
        wall_total += wall
        times, sig = read_dat(os.path.basename(net).replace(".net", ".dat"))
        drift = window_drift(times, sig["vpump.Vt"], 100e-6)
        if drift < gate_v:
            converged = True
            break
        stop *= 2.0
    n_tail = 2000
    vp_ss = sum(sig["vpump.Vt"][-n_tail:]) / n_tail
    return {"vp_ss": round(vp_ss, 6), "stop_ms": stop,
            "wall_s": round(wall_total, 1),
            "tau_pump_s": tau_pump, "tau_zener_s": tau_zener,
            "drift_v": drift if drift == drift else None,
            "converged": converged}


def window_drift(times, vp, win_s):
    """|mean(vp, last win) - mean(vp, prior win)| (stationarity gate)."""
    t_end = times[-1]
    a = [v for t, v in zip(times, vp) if t > t_end - win_s]
    b = [v for t, v in zip(times, vp) if t_end - 2 * win_s < t <= t_end - win_s]
    if len(a) < 2 or len(b) < 2:
        return float("inf")
    return abs(sum(a) / len(a) - sum(b) / len(b))


def pass_b(cfg, state):
    """Fine window [4.9, 5.0] ms from the pass A equilibrium ICs.

    C17 IC stays 0: the 50 us pre-window absorbs its relaxation
    (tau = RG*C17 = 5 us); the C19/C18 ICs come from the settled pass A."""
    p = PRE_REGISTERED["pass_b"]
    net = gen_netlist(cfg, "b", 0.0, state["vp_ss"], state["vp_ss"],
                      p["stop_ms"], p["points"], start_ms=p["start_ms"])
    # anti-hang guard from the probe measurement (_pbX: 100 us window took
    # 3114 s; the non-convergence density of the C17-relaxation transient
    # dominates, the 0.5 ns output grid is output-only); v3 default of
    # 1800 s killed the pilot pass B just short of its ~3.1 ks completion
    wall, err = run_qucsator(net, timeout_s=9600)
    times, sig = read_dat(os.path.basename(net).replace(".net", ".dat"))
    meas = measures(times, sig, p["meas_from_ms"] * 1e-3)
    meas["wall_s"] = round(wall, 1)
    return meas


# ---------------------------------------------------------------------------
# ngspice reference rows (settled 50 ms re-runs, same engine as the
# pre-committed pump_results.json) + config runner + checks
# ---------------------------------------------------------------------------
REF_JSON = os.path.join(HERE, "ngspice_ref_50ms.json")


def ngspice_ref_rows(force=False):
    """All 7 configs through the ngspice deck at stop 50 ms (settled)."""
    if os.path.exists(REF_JSON) and not force:
        with open(REF_JSON) as fh:
            return json.load(fh)["rows"]
    rows = []
    for cfg in PRE_REGISTERED["configs"]:
        r = ngspice_run_one(cfg["f_mhz"], cfg["c17"],
                            stop_ms=50.0, win_ms=49.95)
        rows.append(r)
        print("  ngspice ref %s: vp=%.3f iz=%.3f mA"
              % (cfg["name"], r["vp_avg"], r["iz_avg"] * 1e3), flush=True)
    with open(REF_JSON, "w") as fh:
        json.dump({"grade": "ngspice 50 ms settled re-runs by sim_qucs",
                   "rows": rows}, fh, indent=2)
    return rows


def run_config(cfg, ref_rows):
    """Pass A + pass B + pre-registered checks vs the ngspice row."""
    ref = next((r for r in ref_rows
                if abs(r["f_clk_mhz"] - cfg["f_mhz"]) < 1e-9
                and r["c17"] == cfg["c17"]), None)
    if ref is None:
        raise RuntimeError("no ngspice reference row for %s" % cfg["name"])
    state = pass_a(cfg)
    meas = pass_b(cfg, state)
    band = PRE_REGISTERED["checks"]
    checks = [
        ("vp_avg within %.2f V of ngspice (%.3f V)"
         % (band["vp_avg_abs_v"], ref["vp_avg"]),
         abs(meas["vp_avg"] - ref["vp_avg"]) <= band["vp_avg_abs_v"]),
        ("iz_avg within [%.1f, %.1f]x of ngspice (%.3f mA)"
         % (band["iz_ratio_band"][0], band["iz_ratio_band"][1],
            ref["iz_avg"] * 1e3),
         band["iz_ratio_band"][0] * ref["iz_avg"]
         <= meas["iz_avg"] <= band["iz_ratio_band"][1] * ref["iz_avg"]),
        ("ripple < %.0f mV pp" % (band["vp_pp_max_v"] * 1e3),
         meas["vp_pp"] < band["vp_pp_max_v"]),
        ("M1 trough clamped at 3V3 - Vf (m1_min > %.1f V)"
         % band["m1_min_min_v"],
         meas["m1_min"] > band["m1_min_min_v"]),
        ("peak currents < %.0f mA (HC04 port limit)"
         % (band["peak_max_a"] * 1e3),
         max(meas["id2_pk"], meas["id3_pk"], meas["iclk_pk"])
         < band["peak_max_a"]),
    ]
    return {
        "config": cfg,
        "pass_a": state,
        "measures": {k: round(v, 8) for k, v in meas.items()},
        "ngspice_ref_50ms": {k: (round(v, 8) if isinstance(v, (int, float))
                                 else v) for k, v in ref.items()},
        "checks": [{"name": n, "pass": bool(p)} for (n, p) in checks],
        "all_pass": all(p for (_, p) in checks),
    }


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pilot"
    if mode == "pilot":
        cfg = PRE_REGISTERED["configs"][1]          # f9p09_c100n
        t0 = time.time()
        state = pass_a(cfg)
        t1 = time.time()
        print("pass A: stop=%.1f ms wall=%.1f s (tau_pump=%.3g s, "
              "tau_zener=%.3g s, drift=%.2e V, converged=%s)"
              % (state["stop_ms"], state["wall_s"], state["tau_pump_s"],
                 state["tau_zener_s"], state["drift_v"] or -1,
                 state["converged"]))
        print("  vp_ss=%.4f V" % state["vp_ss"])
        meas = pass_b(cfg, state)
        print("pass B: wall=%.1f s -> vp_avg=%.4f vp_pp=%.2e m1_min=%.3f "
              "id2_pk=%.4f" % (meas["wall_s"], meas["vp_avg"],
                               meas["vp_pp"], meas["m1_min"],
                               meas["id2_pk"]))
        print("pilot total: %.1f s wall" % (time.time() - t0))
        return
    if mode == "ngspice":
        ngspice_ref_rows(force="--force" in sys.argv)
        return
    out = {
        "grade": "sim_qucs v3 (qucsator_rf 1.0.7 / Qucs-S 26.1.1)",
        "pre_registered": PRE_REGISTERED,
        "configs": [],
    }
    ref_rows = ngspice_ref_rows()
    # v3: pass A is ~1-2 h per config (zener-regime non-convergence cost),
    # so configs run concurrently (one qucsator per config, 12 cores).
    print("running qucsator x%d configs concurrently ..." %
          len(PRE_REGISTERED["configs"]), flush=True)
    with mp.Pool(len(PRE_REGISTERED["configs"])) as pool:
        out["configs"] = pool.starmap(
            run_config, [(cfg, ref_rows) for cfg in PRE_REGISTERED["configs"]])
    for c in out["configs"]:
        print("  %-14s passA stop=%.1f ms drift=%.2e converged=%s"
              % (c["config"]["name"], c["pass_a"]["stop_ms"],
                 c["pass_a"]["drift_v"] or -1, c["pass_a"]["converged"]),
              flush=True)
    fails = [c["config"]["name"] for c in out["configs"] if not c["all_pass"]]
    out["note"] = ("all_pass is cross-engine self-consistency under the "
                   "pre-registered bands vs the ngspice reference, NOT a "
                   "hardware go/no-go; as_drawn rows carry the design "
                   "verdict, C17 sweep rows are margin probes.")
    with open(os.path.join(HERE, "qucs_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print("qucs_results.json written; configs: %d, failing: %d"
          % (len(out["configs"]), len(fails)))


if __name__ == "__main__":
    main()
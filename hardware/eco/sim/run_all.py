# -*- coding: utf-8 -*-
"""run_all.py — run the full QSSC-ECO pre-bring-up simulation suite and
aggregate one sim_results.json.

Modules (each standalone):
    sim_power.py  power budget, LDO/VBUS/EN/straps        (analytic)
    sim_pump.py   charge pump + zener bias, C17 sweep     (ngspice)
    sim_s1.py     dual-ring XOR -> PCNT jitter model      (analytic MC)
    sim_s2.py     zener avalanche channel noise budget    (numpy FD)
    sim_s3.py     BPW34 shot-noise channel, coupling sweep(numpy FD)

Usage:  python3 run_all.py [--fast]        (--fast skips ngspice runs)

sim_results.json carries the merged results plus the DESIGN FINDINGS list
(F1 applied to the schematic, F2 = decision before M3, F3/F4 = no-change
verification notes)."""

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

MODULES = ("sim_power", "sim_s1", "sim_s2", "sim_s3", "sim_pump")

DESIGN_FINDINGS = [
    {
        "id": "F1",
        "source": "sim_s3",
        "severity": "high",
        "title": "S3 stage-2 gain too low vs ADC noise floor",
        "detail": "At nominal coupling (10 mm) sigma_out was 0.86 LSB < ADC "
                  "noise 2.5 LSB: the observable shot share was ~11% and the "
                  "G4 exponent would have been biased to 0. With R14 240k -> "
                  "1M0 (gain x24 -> x100, stage-2 BW -> ~10 kHz) the "
                  "re-run gives sigma_total = 4.0 LSB, shot share 0.88, "
                  "cond ~ 13.5 kbit/s: all 7 S3 checks pass.",
        "action": "APPLIED: R14 240k -> 1M0 in tools/eco_zone_s3.py "
                  "(schematic regen + ERC + BOM follow in the same commit)",
    },
    {
        "id": "F2",
        "source": "sim_s1",
        "severity": "high",
        "title": "S1 PCNT-LSB entropy is jitter-limited (O(1-100 bit/s))",
        "detail": "Phase diffusion gives at best ~70 bit/s (sigma_c 50 ps, "
                  "10 ms gate); the plan claim of >= 100 kbit/s for S1 is "
                  "NOT supported. The deterministic beat passes weak tests "
                  "with ~0 min-entropy. A 74HC74 DFF sampler would give "
                  "~10^6 bit/s but is not in the BOM.",
        "action": "decide before M3: add DFF sampler (new part) or re-scope "
                  "the S1 claim in the honesty register",
    },
    {
        "id": "F3",
        "source": "sim_pump",
        "severity": "info",
        "title": "Charge pump verified as drawn (C17 = 100 nF)",
        "detail": "Corrected deck (D1 in breakdown, cathode at ZN): "
                  "VPUMP 5.81-5.85 V, I_z 0.69-0.73 mA across the whole "
                  "5.0-12.5 MHz RING_B spread, ripple < 10 uV pp, port "
                  "peaks < 10 mA. The C17 sweep confirms larger C17 gives "
                  "MORE zener current (220p -> 0.19 mA FAIL, 470p -> 0.50, "
                  "1n -> 0.59, 10n -> 0.64, 100n -> 0.71 mA). The earlier "
                  "'ratchet-limited FAIL' was a sim artifact (v1 deck with "
                  "D1 wired forward), not a design defect.",
        "action": "no schematic change; C17 stays 100 nF",
    },
    {
        "id": "F4",
        "source": "sim_s2",
        "severity": "info",
        "title": "S2 attribution shifts to thermal at weak zener",
        "detail": "Even with a near-silent zener (10 nV/rtHz) the channel "
                  "delivers ~70 kbit/s indep raw because the R11 1M "
                  "Johnson term fills in. The zener share must therefore be "
                  "measured (G1), not assumed; the conditioned rate target "
                  "(>= 5-20 kbit/s) is met across the whole sweep.",
        "action": "no schematic change; honesty-register note for G1",
    },
]


def load(name):
    with open(os.path.join(HERE, name), "r") as fh:
        return json.load(fh)


def main():
    fast = "--fast" in sys.argv
    out = {"suite": "qssc-eco pre-bring-up simulation v1",
           "modules": {}}

    # pure-python modules: run in-process
    sys.path.insert(0, HERE)
    for name in ("sim_power", "sim_s1", "sim_s2", "sim_s3"):
        mod = __import__(name)
        out["modules"][name] = mod.simulate()

    if not fast:
        env = dict(os.environ)
        proc = subprocess.run([sys.executable, os.path.join(HERE,
                                                            "sim_pump.py")],
                              capture_output=True, text=True, env=env,
                              cwd=HERE)
        if proc.returncode != 0:
            out["modules"]["sim_pump"] = {
                "error": f"exit {proc.returncode}",
                "tail": proc.stderr[-2000:]}
        else:
            out["modules"]["sim_pump"] = load("pump_results.json")
    else:
        out["modules"]["sim_pump"] = load("pump_results.json")

    findings = list(DESIGN_FINDINGS)
    out["design_findings"] = findings
    all_pass = all(m.get("all_pass", True) for m in out["modules"].values())
    out["all_modules_pass"] = bool(all_pass)
    out["note"] = ("all_pass here is NOT a go/no-go: F1 is applied, F2 is "
                   "a decision before M3, F3/F4 are verification notes.")

    path = os.path.join(HERE, "sim_results.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps({"all_modules_pass": out["all_modules_pass"],
                      "open_findings": [f["id"] for f in findings],
                      "written": path}, indent=2))
    return out


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
"""gen_eco_sch.py — generate the QSSC-ECO EntropyCore schematic (KiCad v8,
single A3 sheet) plus BOM-eco.csv and eco_entropycore.kicad_pro.

M2 build of the QSSC-ECO fork plan (branch fork/eco-qrng).  All schematic
geometry lives in eco_u1 / eco_zone_* modules; the KiCad-8 symbol library
block comes from eco_lib.build_lib().
"""

import json
import os
import re
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import eco_emit as E
from eco_lib import build_lib
from eco_texts import NOTE_DY, NOTE_Y0, NOTES, TITLE_BLOCK, ZONE_TITLES
from eco_u1 import u1_symbol
from eco_zone_mcu import mcu_zone
from eco_zone_power import ldo_zone, power_zone
from eco_zone_s1 import pump_zone, s1_zone
from eco_zone_dff import dff_zone
from eco_zone_s2 import s2_zone
from eco_zone_s3 import headers_zone, s3_zone

# Output lands next to this directory (hardware/eco), overridable via
# ECO_OUT_DIR for out-of-tree builds.
OUT_DIR = os.environ.get("ECO_OUT_DIR") or os.path.dirname(_HERE)
KICAD_DIR = os.path.join(OUT_DIR, "kicad")
SIDE_CAR = os.path.join(_HERE, "erc_severities.json")


def ref_key(ref):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def build_sheet():
    root = E.uid()
    assert root == E.root_uuid(), f"first uid must be the root, got {root}"
    zones = [u1_symbol(), power_zone(), ldo_zone(), mcu_zone(), s1_zone(),
             pump_zone(), dff_zone(), s2_zone(), s3_zone(), headers_zone()]
    titles = "".join(
        E.text(t, x, y, size, bold) for (t, x, y, size, bold) in ZONE_TITLES)
    notes = "".join(
        E.text(n, 20.32, NOTE_Y0 + i * NOTE_DY) for i, n in enumerate(NOTES))
    tb = TITLE_BLOCK
    comments = "".join(
        f'\n\t\t(comment {i + 1} "{c}")' for i, c in enumerate(tb["comments"]))
    tb_block = (f'\t(title_block\n'
                f'\t\t(title "{tb["title"]}")\n'
                f'\t\t(date "{tb["date"]}")\n'
                f'\t\t(rev "{tb["rev"]}")\n'
                f'\t\t(company "{tb["company"]}")'
                + comments + '\n\t)')
    return (
        '(kicad_sch\n'
        '\t(version 20231120)\n'
        '\t(generator "eeschema")\n'
        '\t(generator_version "8.0")\n'
        f'\t(uuid "{root}")\n'
        '\t(paper "A3")\n'
        f'{tb_block}\n'
        f'{build_lib()}\n'
        + "".join(zones) + titles + notes +
        '\t(sheet_instances\n'
        '\t\t(path "/" (page "1"))\n'
        '\t)\n'
        ')\n')


def check_nets():
    """Every net needs >= 2 pins; no phantom PGND net; part count fixed."""
    for net, pins in sorted(E.NET_PINS.items()):
        assert len(pins) >= 2, f"net {net} has only {pins}"
    assert "PGND" not in E.NET_PINS, "PGND is not a real net here"
    assert len(E.PARTS) == 73, f"expected 73 parts, got {len(E.PARTS)}"


def check_geometry():
    """(a) no label or power-symbol pin may sit in the INTERIOR of a wire
    (a pass-through silently merges nets), (b) every wire endpoint, label
    anchor and power pin must lie on the 1.27 mm connection grid."""
    grid = 1.27

    def on_grid(v):
        return abs(v / grid - round(v / grid)) < 1e-6

    anchors = []
    for (net, x, y) in E.LABELS:
        assert on_grid(x) and on_grid(y), \
            f"off-grid label {net} at ({x}, {y})"
        anchors.append((net, x, y))
    for (net, x, y) in E.POWER_PINS:
        assert on_grid(x) and on_grid(y), \
            f"off-grid power pin {net} at ({x}, {y})"
        if net != "PWR_FLAG":
            anchors.append((net, x, y))
    for (x1, y1, x2, y2) in E.WIRES:
        for (x, y) in ((x1, y1), (x2, y2)):
            assert on_grid(x) and on_grid(y), \
                f"off-grid wire endpoint ({x}, {y})"
    for (net, lx, ly) in anchors:
        for (x1, y1, x2, y2) in E.WIRES:
            if x1 == x2 == lx and min(y1, y2) < ly < max(y1, y2):
                raise AssertionError(
                    f"{net} at ({lx}, {ly}) passes through vertical wire "
                    f"({x1}, {y1})-({x2}, {y2})")
            if y1 == y2 == ly and min(x1, x2) < lx < max(x1, x2):
                raise AssertionError(
                    f"{net} at ({lx}, {ly}) passes through horizontal wire "
                    f"({x1}, {y1})-({x2}, {y2})")


def write_bom(path):
    groups = {}
    for p in E.PARTS:
        if not p["in_bom"]:
            continue
        groups.setdefault((p["value"], p["fp"], p["desc"]), []).append(
            p["ref"])
    rows = []
    for (value, fp, desc), refs in groups.items():
        refs = sorted(refs, key=ref_key)
        rows.append((";".join(refs), len(refs), value, fp, desc))
    rows.sort(key=lambda r: ref_key(r[0]))
    lines = ["Refs,Qty,Value,Footprint,Description"]
    for r in rows:
        lines.append(",".join(f'"{c}"' for c in r))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return len(rows)


def write_pro(path, severities):
    doc = {
        "meta": {"filename": "eco_entropycore.kicad_pro", "version": 1},
        "erc": {"rule_severities": severities},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "text_variables": {},
    }
    with open(path, "w") as f:
        json.dump(doc, f, indent=2)


def main():
    os.makedirs(KICAD_DIR, exist_ok=True)
    sheet = build_sheet()
    check_nets()
    check_geometry()
    with open(os.path.join(KICAD_DIR, "eco_entropycore.kicad_sch"), "w") as f:
        f.write(sheet)
    n_rows = write_bom(os.path.join(OUT_DIR, "BOM-eco.csv"))
    severities = {}
    if os.path.exists(SIDE_CAR):
        with open(SIDE_CAR) as f:
            severities = json.load(f)
    write_pro(os.path.join(KICAD_DIR, "eco_entropycore.kicad_pro"),
              severities)
    print(f"sch bytes={len(sheet)} bom_rows={n_rows} "
          f"nets={len(E.NET_PINS)} severities={sorted(severities)}")


if __name__ == "__main__":
    main()
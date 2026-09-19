# -*- coding: utf-8 -*-
"""eco_pcb.py — PCB builder for the QSSC-ECO EntropyCore board (M2b).

Pipeline (deterministic, rerunnable):
  1. parse netlist.kicad_net (the generated schematic = source of truth)
  2. place footprints on a 60x45 mm 2-layer board (PLACEMENT table)
  3. assign nets to pads by (ref, pad number); J1 gets an explicit pad map
     (schematic pins 1..7 -> HRO receptacle pads A1..B12, parallel contacts
     and shield tied on the PCB)
  4. maze-route every non-GND net (A* on a 0.25 mm grid, 2 copper layers,
     power nets first and wider)
  5. guard ring around the S3 shot-noise zone (F.Cu), GND pours on both
     layers, star via cluster at the TIA, stitching vias, zone fill
  6. silkscreen labels, save eco_entropycore.kicad_pcb

Guard-ring note (plan §2.4 deviation, disclosed): the ring is a GND shield
on F.Cu; the S3 area ground ties to the main pour through a dedicated via
cluster (the star point). A strictly split analog return (net-tie / split
plane) is deferred to v0.2 — same-net zone isolation is not enforceable in
KiCad without a net-tie footprint.

Run:  python3 eco_pcb.py                # full pipeline
      python3 eco_pcb.py build check    # placement + pad-clearance only
"""

import heapq
import os
import re
import sys
from collections import deque

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.path.join(HERE, "..", "kicad")
NETLIST = os.path.join(KICAD, "netlist.kicad_net")
OUT_PCB = os.path.join(KICAD, "eco_entropycore.kicad_pcb")
LIBS = os.path.join(KICAD, "libs")

BOARD_W, BOARD_H = 60.0, 45.0

# ---------------------------------------------------------------------------
# netlist parsing
# ---------------------------------------------------------------------------

def parse_netlist(path):
    txt = open(path).read()
    parts = {}
    for b in re.split(r'\t\(comp\n', txt)[1:]:
        ref = re.search(r'\(ref "([^"]+)"\)', b).group(1)
        val = re.search(r'\(value "([^"]+)"\)', b).group(1)
        fp = re.search(r'\(footprint "([^"]+)"\)', b).group(1)
        parts[ref] = (val, fp)
    nets = {}
    ntxt = txt[txt.index("(nets"):]
    for b in re.split(r'\t\(net\n', ntxt)[1:]:
        m = re.search(r'\(name "([^"]+)"\)', b)
        if not m:
            continue
        nm = m.group(1).lstrip("/")
        pins = re.findall(r'\(ref "([^"]+)"\)\s*\n\s*\(pin "([^"]+)"\)', b)
        nets[nm] = pins
    return parts, nets


def fp_dir(fp_id):
    return os.path.join(LIBS, fp_id.split(":")[0] + ".pretty")


# ---------------------------------------------------------------------------
# placement  (x, y mm, rot deg; board origin = top-left corner)
# ---------------------------------------------------------------------------

PLACEMENT = {
    # connectors
    "J2": (3.5, 8.0, 0),        # GPIO header, left edge
    "J3": (57.5, 8.0, 0),       # analog header, right edge
    "J1": (10.0, 41.3, 0),      # USB-C, bottom-left
    # MCU + power
    "U1": (20.0, 19.0, 0),      # ESP32-S3-WROOM-1
    "U2": (18.0, 38.0, 0),      # ME6211 LDO
    "C1": (15.5, 35.0, 0),      # VBUS 10u (0.26 south: J1's shell crt
                                # reaches y 36.135)
    "C2": (23.5, 36.0, 0),      # 3V3 10u
    "C16": (20.5, 33.5, 0),     # U1 100n (clears R20's pad corner)     # 3V3 10u bulk
    "C15": (28.6, 35.0, 90),    # EN 1u (out from under SW2's 6x6 body;
                                # 0.85 from R1, 0.905 above SW2's crt)
    "R1": (26.0, 34.5, 90),     # EN pull-up
    "R2": (31.0, 34.5, 90),     # BOOT pull-up
    "R3": (2.0, 40.5, 90),      # IO3 pull-up (moved out of J1's north pocket:
                                # the pocket's only exit is a one-cell canyon
                                # -- R3 there made 3V3/IO3 queue behind the
                                # USB break-out)
    "R4": (30.5, 30.5, 90),     # IO45 pull-down (beside U1.26, out of the
                                # module antenna keep-out)
    "R5": (9.0, 25.0, 90),      # IO46 pull-down (beside U1.16)
    "R6": (12.0, 32.5, 0),      # USBDM 22R
    "R7": (15.5, 32.5, 0),      # USBDP 22R
    "R21": (17.4, 40.75, 0),    # 0.59 east: J1's crt reaches x 15.215 and
                                # R21's own crt started at 14.675   # CC1 5.1k pull-down (east of J1's shell;
                                # A5 escapes south then east at y 39.25 --
                                # under the shell body, legal copper)
    "R22": (21.0, 40.75, 0),    # follows R21 east (0.41 gap; clears SW2
                                # by 0.405 and U2 by 0.325)    # CC2 5.1k pull-down (beside R21; B5 goes
                                # south then B.Cu-hops east past the tab)
    "C9": (24.0, 31.5, 0),      # U1 100n
    "SW1": (32.0, 38.5, 0),     # BOOT button
    "SW2": (23.0, 38.5, 0),     # RESET button
    # S3 shot-noise zone (guard ring x 32..54.5, y 2..14)
    "D4": (42.5, 4.0, 0),       # BPW34 photodiode
    "D5": (36.0, 4.0, 0),       # illuminator LED
    "R18": (30.5, 3.0, 90),     # LED_A -> LED_S3 330R
    "U4": (43.0, 10.0, 90),     # TLV9002 TIA + gain stage
    "R14": (48.5, 10.0, 90),    # 1M feedback (gain -100)
    "R17": (51.5, 10.0, 90),    # S3OUT -> ADC_S3 1k
    "R13": (37.0, 10.0, 90),    # VREF -> S3FB 10k
    "R12": (33.5, 11.0, 90),    # TIA feedback 100k
    "R15": (34.0, 8.5, 0),      # S3IN2 bias 1M
    "C11": (37.5, 6.0, 0),      # TIA feedback 4.7p
    "C12": (37.5, 12.6, 0),     # S3TIA -> S3IN2 10n; 12.6 (run 18b: 13.0)
                                # lifts the pads above the ring's north-edge
                                # copper and keeps 0.266 to TP2's copper
    "C8": (50.5, 6.5, 0),       # U4 100n (east: pad 47.05 sat on D4's
                                # body edge 47.34; now 1.71 clear)
    "TP2": (35.25, 11.25, 0),   # S3TIA test point
    "C14": (30.6, 13.5, 90),    # ADC_S3 10n filter (clear of U1.38's pad)
    # S1 ring-oscillator zone
    "U5": (38.5, 18.0, 90),     # 74HC04 ring 1
    "U6": (48.5, 18.0, 90),     # 74HC04 ring 2
    "U7": (38.5, 25.5, 90),     # 74HC86 XOR arbiter (>=9.0mm below U5: the
                                # SOIC-14 body is 8.7mm long -- 24.5 overlapped)
    "U8": (48.5, 25.5, 90),     # 74HC74 race sampler (F2), same spacing rule
    "C3": (32.75, 18.0, 90),    # U5 100n
    "C4": (55.25, 18.0, 90),    # U6 100n
    "C5": (32.5, 24.5, 90),     # U7 100n (0.49 from U7's pad edge)
    "C6": (55.2, 21.7, 90),     # U8 100n (north between C4 and C18: 0.51
                                # above C4, 0.61 below C18, 0.425 off J3)
    "C21": (39.25, 30.5, 0),    # U8 100n (F2, 0.34 right of C10.2)
    "TP7": (32.5, 30.0, 0),     # DFF_Q test point (beside U1.26; the old
                                # (48.5, 33) hit U3's pads and D1's body)
    "TP4": (50.9, 42.5, 0),     # PUMP_CLK test point (south of U3: the
                                # old spot sat in U3/R9's pad corridor)
    # S2 zener-avalanche zone (bottom-right)
    "D1": (42.0, 31.0, 0),      # BZX55C5V1 zener (THT)
    "D2": (52.5, 31.5, 90),     # BAT54 pump diode (SW into the U8/R8 slot:
                                # 0.81 below U8, 0.48 west of R8,
                                # 1.71 west of D3, 0.31 above U3)
    "D3": (57.5, 28.5, 90),     # BAT54 pump diode (1.1 from D2's pad 2)
    "U3": (47.5, 37.0, 90),     # TLV9002 amp + VREF buffer
    "C17": (41.5, 33.0, 0),     # pump cap 100n (frees R23's pad row)
    "C18": (53.9, 25.5, 90),    # VPUMP 100n
    "C19": (57.5, 33.0, 90),    # VPUMP 10u
    "R8": (55.5, 34.0, 90),     # VPUMP -> ZN 1k (0.6 from C19's pads)
    "C10": (36.0, 31.0, 0),     # ZN -> S2IN 100n
    "R11": (39.0, 34.5, 90),    # S2IN bias 1M (0.35 from C17's pad 1)
    "R9": (52.5, 37.0, 90),     # S2AMP feedback 100k
    "R10": (56.5, 42.0, 90),    # S2FB -> VREF 1k
    "R16": (33.3, 34.5, 90),    # S2AMP -> ADC_S2 1k (out from under SW1's
                                # body; 0.55 from R2, 0.23 west of C20)
    "C13": (41.0, 41.0, 0),     # ADC_S2 100n
    "C7": (44.5, 41.5, 0),      # U3 100n
    "TP1": (20.9, 38.5, 0),     # S2AMP test point.  The U2<->SW2 window is
                                # ~1.45 mm wide and the 1.5 mm test pad fits
                                # nowhere overlap-free: 21.5 shorted SW2 pad 1
                                # (run 29), 20.5 left 0.0014 mm to U2's east
                                # pads (run 40: SOT-23-5 pads reach x 19.8) --
                                # 20.9 keeps 0.35 mm copper clearance both
                                # sides; the 0.15 mm courtyard overlaps each
                                # side are a hand-assembly non-issue
                                # (courtyards_overlap -> warning in pro)
    "TP6": (56.5, 38.5, 0),     # VPUMP test point
    # VREF divider + reservoir
    "R23": (44.0, 34.5, 90),    # 3V3 -> VREFD 10k (0.59 from U3's pads)
    "R24": (44.0, 38.0, 90),    # VREFD -> GND 10k (0.59 from U3.1)
    "R25": (42.0, 38.0, 90),    # VREFB -> VREF 100R (0.6 from R24)
    "C20": (36.0, 34.5, 0),     # VREF 10u
    "TP3": (33.4, 31.9, 0),     # VREF test point (was under SW1's body;
                                # now in the TP7/C10 slot, 0.2 gaps)
    # LEDs
    "D6": (6.0, 30.0, 0),       # power LED
    "R19": (6.0, 27.0, 90),     # PWRLED 1k
    "D7": (10.5, 30.0, 0),      # status LED (0.77 from U1.15's pad edge)
    "R20": (17.5, 30.5, 0),     # ST_LED 1k (0.55 below U1's foot row)
    # test points, rails
    "TP5": (28.0, 31.0, 0),     # 3V3 test point
}

# ---------------------------------------------------------------------------
# J1 USB-C pad mapping: schematic symbol pins 1..7 -> receptacle pads.
# Parallel contacts + shell are tied on the PCB (VBUS/GND/D+/D-).
# ---------------------------------------------------------------------------
J1_MAP = {
    "1": "A4",      # VBUS
    "2": "A7",      # USB D-
    "3": "A6",      # USB D+
    "4": "A5",      # CC1
    "5": "B5",      # CC2
    "6": "A1",      # GND
    "7": "B1",      # GND
}
J1_EXTRA = {        # more pads joined into the same net (copper ties)
    "VBUS": ["B4", "A9", "B9"],
    "GND": ["A12", "B12", "S1"],   # incl. shell tabs -> chassis ground
}
# USBDM/USBDP deliberately do NOT tie their B-row contacts (B7/B6): the
# receptacle parallels D+/D- across the A/B rows internally, so the PCB
# copper tie is electrically redundant -- and topologically unroutable
# here.  The 0.5 mm pad pitch interleaves B7/A6/A7/B6 (0.3 mm pads), so a
# same-layer tie for one pair must cross the other pair's pads and a
# layer-hop via cannot clear the neighbouring fanout columns.  Leave B6/B7
# unnetted (like the NC pads); D+/D- connect through R6/R7.
J1_NC = ("A8", "B8")    # SBU1/SBU2 unused
J1_FLOAT = ("",)        # unnumbered mounting anchors: floating (mechanical)

# 0.30, not 0.40: the J1 power pins and the USB data pins sit on a 0.5 mm
# pitch, and a 0.40 mm track leaves only 0.175 mm edge clearance to a
# 0.25 mm neighbour (run 29: 6 clearance findings) -- 0.30 leaves 0.225.
# 0.30 mm / 1 oz still carries ~0.7 A at a 10 C rise; the module's Wi-Fi
# burst peak is ~0.35 A.
POWER_NETS = {"3V3": 0.30, "VBUS": 0.30, "VPUMP": 0.30}
SIGNAL_W = 0.25
RING_W = 0.50
VIA_PAD, VIA_DRILL = 0.60, 0.30

NETITEMS = {}       # net name -> NETINFO_ITEM (module-global, SWIG-safe)

# Via centres forbidden inside the antenna-keepout escape corridor.  The
# keepout occupies board-space x 11..29, y 3.25..9.75 (F.Cu+B.Cu; the
# coordinates are stored absolute inside U1's footprint) and a via's
# copper radius is 0.30 mm, so a centre at x 29.0 or 29.25 (grid ix 116,
# 117) still pushes 0.30 / 0.05 mm of copper into the zone -- run 29 drew
# exactly that via at (29.25, 9.75).  Vias are legal again from x 29.5
# (ix 118, copper from 29.20).  y range 2.95..10.05 = zone y span widened
# by the via radius.  Tracks stay unblocked here: a 0.25 mm track centred
# at ix 116/117 would clip the zone too, but no track ever ran there (run
# 29 had zero track-in-keepout findings) and over-blocking the corridor
# would strand U1's east pad escapes.  Filled by reserve_antenna(),
# consumed by route_net().
ANT_VIA_BLOCK = set()


def mm(v):
    return pcbnew.FromMM(v)


def vec(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def from_nm(v):
    return v / 1e6


def get_pad(board, ref, pin):
    """pad lookup with J1 schematic->receptacle mapping"""
    fp = board.FindFootprintByReference(ref)
    if fp is None:
        return None
    if ref == "J1":
        pin = J1_MAP.get(pin, pin)
        if pin in J1_FLOAT:
            return None
    return fp.FindPadByNumber(pin)


def pad_xy(pad):
    return from_nm(pad.GetPosition().x), from_nm(pad.GetPosition().y)


# ---------------------------------------------------------------------------
# phase 1-3: board construction
# ---------------------------------------------------------------------------

def build_board(parts, nets, log):
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(2)

    for (x1, y1, x2, y2) in ((0, 0, BOARD_W, 0), (BOARD_W, 0, BOARD_W, BOARD_H),
                             (BOARD_W, BOARD_H, 0, BOARD_H), (0, BOARD_H, 0, 0)):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(vec(x1, y1))
        seg.SetEnd(vec(x2, y2))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)

    # GND first: net codes are handed out in creation order, and every
    # GND-bound item the generator adds itself (ring tracks, stitching
    # vias, pours) kept flipping to a random other net in the saved file
    # (run 17: S3IN2, run 29: ADC_S3, run 37/38: S3TIA) while GND sat at
    # the highest net code (47) -- items the ROUTER bound at low codes
    # never flipped, and with GND at code 1 on a scratch board the flip
    # never happened either.  Low code, no flip.
    ni = pcbnew.NETINFO_ITEM(board, "GND")
    board.Add(ni)
    NETITEMS["GND"] = ni
    for name in nets:
        if name == "GND":
            continue
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        NETITEMS[name] = ni

    for ref, (val, fp_id) in sorted(parts.items()):
        if ref not in PLACEMENT:
            raise SystemExit(f"no placement for {ref}")
        x, y, rot = PLACEMENT[ref]
        fp = pcbnew.FootprintLoad(fp_dir(fp_id), fp_id.split(":")[1])
        if fp is None:
            raise SystemExit(f"cannot load footprint {fp_id}")
        board.Add(fp)
        fp.SetPosition(vec(x, y))
        fp.SetOrientationDegrees(rot)
        fp.SetReference(ref)
        fp.SetValue(val)

    missing = []
    for name, pins in nets.items():
        for ref, pin in pins:
            pad = get_pad(board, ref, pin)
            if pad is None:
                missing.append((ref, pin, name))
                continue
            pad.SetNet(NETITEMS[name])
    # J1 parallel contacts
    j1 = board.FindFootprintByReference("J1")
    extra_of = {}
    for netname, nums in J1_EXTRA.items():
        for n in nums:
            extra_of[n] = netname
    for pad in j1.Pads():
        num = pad.GetNumber()
        if num in extra_of:
            pad.SetNet(NETITEMS[extra_of[num]])
        elif num in J1_NC or num in J1_FLOAT:
            pass
    # Same-number pads are one internal node: SW_PUSH_6mm models its two
    # solder-side contacts as pads "1","1" and "2","2", U1's EPAD is 11
    # overlapping "41" copies.  FindPadByNumber nets only the first hit, so
    # the twins carried no net and DRC reported every trace crossing their
    # copper as a short (run 37: 12x SW2 pad 1 <no net> vs EN at 29.5,38.5)
    # -- propagate the net of any netted pad to its same-number siblings
    for fp in board.GetFootprints():
        groups = {}
        for pad in fp.Pads():
            groups.setdefault(pad.GetNumber(), []).append(pad)
        for num, plist in groups.items():
            src = next((p for p in plist if p.GetNetCode() != 0), None)
            if src is None:
                continue
            ni = NETITEMS.get(src.GetNetname())
            if ni is None:
                continue
            for p in plist:
                if p.GetNetCode() == 0:
                    p.SetNet(ni)
    if missing:
        for m in missing:
            log(f"  !! netlist pin without footprint pad: {m}")
    else:
        log("  all netlist pins mapped to pads")
    return board


def check_overlaps(board, log):
    pads = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            pads.append((fp.GetReference(), p))
    bad = 0
    for i in range(len(pads)):
        r1, p1 = pads[i]
        for j in range(i + 1, len(pads)):
            r2, p2 = pads[j]
            if r1 == r2:
                continue
            # ABSOLUTE boxes -- GetSize() is unrotated and wrong for 90deg
            b1, b2 = p1.GetBoundingBox(), p2.GetBoundingBox()
            rx = (from_nm(b1.GetWidth()) + from_nm(b2.GetWidth())) / 2 + 0.25
            ry = (from_nm(b1.GetHeight()) + from_nm(b2.GetHeight())) / 2 + 0.25
            dx = abs(from_nm(p1.GetPosition().x - p2.GetPosition().x))
            dy = abs(from_nm(p1.GetPosition().y - p2.GetPosition().y))
            if dx < rx and dy < ry:
                bad += 1
                if bad <= 40:
                    log(f"  !! pads close: {r1}.{p1.GetNumber()} / "
                        f"{r2}.{p2.GetNumber()} "
                        f"(dx {dx:.2f}, dy {dy:.2f} mm)")
    log(f"  pad clearance issues: {bad}")
    return bad


# ---------------------------------------------------------------------------
# phase 4: maze router
# ---------------------------------------------------------------------------

GRID = 0.25
NX, NY = int(BOARD_W / GRID) + 1, int(BOARD_H / GRID) + 1

# Via centres nearer than 0.80 mm to the board edge push the 0.30 mm annulus
# inside the 0.5 mm edge clearance (run 37: an EN via at x 0.75 left only
# 0.45 mm of copper-to-edge).  Grid ix 4 sits at x 1.00, copper from 0.70.
EDGE_VIA_BLOCK = {(ix, iy)
                  for ix in range(NX) for iy in range(NY)
                  if ix < 4 or ix > NX - 5 or iy < 4 or iy > NY - 5}
F, B = 0, 1
VIA_COST = 12.0

# nets whose pads span this much get an F.Cu step penalty (astar): long nets
# detour to B.Cu so the front layer stays open for short local nets
F_BIAS = {}
F_BIAS_MIN_SPAN = 18.0
F_BIAS_COST = 1.5
# J1's pads have exactly one escape -- the corridor above the signal row.
# These nets route before everything else mines it.
J1_LOCAL = {"VBUS", "CC1", "CC2", "USBDM", "USBDP", "USBDM2", "USBDP2"}

# nets that route right after power, before any other signal: VREF is the
# ADC's reference spine -- 10 pads from the U1 north column across the whole
# board to the east island (R10.2/J3.3).  Routed late it is always sealed
# (runs 22-25: first-pass fail every time, 9/10 pads stuck in run 25); the
# diag floods proved its east island only has ONE B.Cu corridor (x 50.5-58,
# y 36-41.5) which M1's B-run and 3V3's B-band mine away before VREF arrives
CRITICAL_NETS = {"VREF"}

# nets whose pads sit in congested clusters that earlier routes seal shut:
# the diag replays caught all four dying in the FIRST pass inside tiny
# pockets (S3IN2 61, TIA_IN 319, M1 398, PUMP_CLK 324 free cells) fenced
# in by VREF's tier-2 walls, S2IN (span-adjacent, so it routes before
# them) and pad halos -- on a FRESH board every PUMP_CLK pad pair is
# mutually reachable (52188-cell flood, TP4 is NOT structurally sealed).
# PUMP_CLK's span looks big (37 mm) only because TP4.1 is a testpoint
# parked away from the C17 cluster; the pocket constraint is local.
# Pocket-constrained nets must route before the flexible long nets that
# fence them in.  S1_XOR is the same disease at a bigger scale: its three
# pads (U1.4 west, U7.3 centre, J3.6 east PTH) each end up in their own
# flood component on a finished board -- U7.3 in a 33-cell pocket fenced
# by RING_B/VREF/S2IN track marks plus foreign pad halos, J3.6 via-sealed
# with a 90-cell B pocket fenced by VREF halo marks.  The rip-up loop
# cannot save it (run 29 re-failed it in every single round): pocket
# walls that are pad halos carry no marks, so wall_owners never rips
# them -- it just kept ripping 3V3/USBDM2/PWRLED for nothing.  The pads
# are only mutually reachable while the board is still empty, so S1_XOR
# must route before VREF (tier 3) and before S2IN/RING_B (tier 5)
POCKET_NETS = {"S3IN2", "TIA_IN", "M1", "PUMP_CLK", "S1_XOR"}

blocked = {F: set(), B: set()}
net_marks = {}          # net name -> {(ix, iy, layer), ...} it marked
ATTEMPTS = {}           # net name -> how often route_net was called on it


def via_cost_for(name):
    """via cost for this routing attempt: first attempts pay the nominal
    cost, retries get a deterministic per-attempt variation so a rerouted
    net explores a different layer mix instead of re-mining the exact
    corridor it just lost -- the deterministic churn that never converged"""
    if name is None:
        return VIA_COST
    k = ATTEMPTS.get(name, 0)
    if k <= 1:
        return VIA_COST
    h = (sum(map(ord, name)) * 2654435761 + k * 40503) & 0xFFFFFFFF
    return VIA_COST * (1.0 + 0.3 * ((h % 1000) / 999.0 - 0.5))
net_copper = {}         # net name -> [PCB_TRACK/PCB_VIA, ...] its copper
KEEPER = []             # zones / texts: hold the SWIG proxies so the GC
                        # cannot free the C++ objects while the board still
                        # points at them (see add_guard_ring)
TRACKCELLS = {}         # net name -> {(ix, iy, layer), ...} track centrelines
VIA_DISC = tuple((dx, dy) for dx in range(-2, 3) for dy in range(-2, 3)
                 if dx * dx + dy * dy <= 6)   # 2.5 cells = 0.625 mm radius
# centreline discs for POWER nets (run 17: a re-routed 3V3 only saw the
# neighbours' 3x3 signal marks and sat 0.50 mm off an M1 centreline --
# 0.175 mm edge gap, 33 clearance errors on B.Cu).  Signal nets need no
# disc: a power track's 5x5 mark halo already spaces them 0.75 mm apart.
#   signal-vs-power: 0.125 + 0.20 + 0.20 = 0.525 mm -> r2 = 4.41
#   power-vs-power:  0.200 + 0.20 + 0.20 = 0.600 mm -> r2 = 5.76
SIG_PW_DISC = tuple((dx, dy) for dx in range(-3, 4) for dy in range(-3, 4)
                    if dx * dx + dy * dy <= 4.41)
PW_PW_DISC = tuple((dx, dy) for dx in range(-3, 4) for dy in range(-3, 4)
                   if dx * dx + dy * dy <= 5.76)
cell_owners = {}        # (ix, iy, layer) -> {net, ...} nets that marked it
ALLPADCELLS = []        # (ref, number, cells) for every pad, from block_pads
ALLPADVIACELLS = []     # same, always with the Euclidean 0.50 mm via halo
FIXED = (set(), set())  # cells blocked permanently (pad halos, reserves);
                        # rip_net must never release these -- a track's
                        # 3x3 mark_disc halo overlaps pad-halo cells and
                        # puts them into net_marks, so a naive rip would
                        # strip the pad clearance for every later net
RING_BAND = set()       # F cells inside the guard-ring band (reserve_ring);
                        # own-halo release must not free these -- R12.1's
                        # halo reaches 0.74 mm from the ring centreline and
                        # a via released there overlapped the ring copper
PENALTY = [set()]       # dil cells: extra astar cost instead of a hard
                        # wall (run 18: hard dil re-routed 3V3 legally but
                        # walled RING_A/S1_XOR into 19/35-cell pockets)
PEN_W = 4.0             # cost per dil cell: a 10-cell tight crossing (+40)
                        # loses to a ~15-cell detour, so power only squeezes
                        # past signals where no detour exists
_cur_net = [None]       # net currently routing (mark bookkeeping)
_fail_cell = {}         # net -> pad cell its last astar failed from
                        # (wall_owners must dijkstra from THE sealed pad:
                        # run 19 started it at sorted(goals)[0], which for
                        # 27-pad 3V3 sat on the far side of the board and
                        # kept returning irrelevant J2-area miners while
                        # R2.1 stayed sealed in its BOOT/EN/ADC_S2 pocket)


def cell_of(x, y):
    return max(0, min(NX - 1, int(round(x / GRID)))), \
        max(0, min(NY - 1, int(round(y / GRID))))


def mark_disc(ix, iy, layer, r):
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            x, y = ix + dx, iy + dy
            if 0 <= x < NX and 0 <= y < NY:
                blocked[layer].add((x, y))
                if _cur_net[0] is not None:
                    net_marks[_cur_net[0]].add((x, y, layer))
                    cell_owners.setdefault((x, y, layer), set()).add(
                        _cur_net[0])
                else:
                    FIXED[layer].add((x, y))    # reserve marks (no net yet)


def mark_via(ix, iy):
    """clearance disc around a via: the 0.30 mm annulus must keep 0.2 mm
    from foreign copper on BOTH layers; two vias are the worst pair
    (0.30 + 0.20 + 0.30 = 0.80 mm centre distance) and that disc also
    covers tracks (0.30 + 0.125 + 0.20 = 0.625 mm).  A Euclidean disc,
    not a square mark_disc radius -- the square's corners eat corridor
    capacity the router needs"""
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            if dx * dx + dy * dy <= (0.8 / GRID) ** 2 + 1e-9:
                mark_disc(ix + dx, iy + dy, F, 0)
                mark_disc(ix + dx, iy + dy, B, 0)


def pad_cells(pad, grow=0.45):
    """grid cells whose centre lies inside the pad grown by `grow` mm
    (the trace clearance halo); uses the ABSOLUTE bounding box --
    GetSize() is unrotated and wrong for 90deg footprints"""
    bb = pad.GetBoundingBox()
    cx, cy = from_nm(bb.GetCenter().x), from_nm(bb.GetCenter().y)
    hx = from_nm(bb.GetWidth()) / 2 + grow
    hy = from_nm(bb.GetHeight()) / 2 + grow
    out = set()
    ix1, iy1 = cell_of(cx - hx, cy - hy)
    ix2, iy2 = cell_of(cx + hx, cy + hy)
    for ix in range(ix1, ix2 + 1):
        for iy in range(iy1, iy2 + 1):
            px, py = ix * GRID, iy * GRID
            if cx - hx <= px <= cx + hx and cy - hy <= py <= cy + hy:
                out.add((ix, iy))
    return out


def via_block_cells(pad, keep=0.50):
    """grid cells whose centre is closer than `keep` mm to the pad copper
    (Euclidean point-to-rect distance): a via's 0.30 mm annulus plus 0.20 mm
    clearance must sit >= 0.50 mm from every foreign pad.  pad_cells' grown
    rect over-blocks -- it kills the cells beyond a rect corner that a
    diagonal measurement allows, and those corner cells are exactly the via
    spots the dense clusters route through"""
    bb = pad.GetBoundingBox()
    cx, cy = from_nm(bb.GetCenter().x), from_nm(bb.GetCenter().y)
    hx, hy = from_nm(bb.GetWidth()) / 2, from_nm(bb.GetHeight()) / 2
    out = set()
    ix1, iy1 = cell_of(cx - hx - keep, cy - hy - keep)
    ix2, iy2 = cell_of(cx + hx + keep, cy + hy + keep)
    for ix in range(ix1, ix2 + 1):
        for iy in range(iy1, iy2 + 1):
            dx = max(0.0, abs(ix * GRID - cx) - hx)
            dy = max(0.0, abs(iy * GRID - cy) - hy)
            if (dx * dx + dy * dy) ** 0.5 < keep - 1e-9:
                out.add((ix, iy))
    return out


def block_pads(board):
    """pads keep other nets out of their clearance zone; the owning net
    un-blocks its own pads' cells again in route_net (same-net copper may
    fill the clearance region).  SMD pads only exist on F.Cu, so their
    halos block only F -- B.Cu routing under a footprint is legal copper
    and is what keeps dense clusters (U1, U3) routable.  PTH pads drill
    through the board, so they block both layers.

    J1's connector pads are 0.3 mm wide at 0.5 mm pitch: the standard
    0.45 mm trace halo (0.20 clearance + 0.125 half a signal trace, with
    margin) would still pinch the row, so J1's trace halo is 0.30 mm.  The
    fanout runs perpendicular to the row on the pad's own centre-line,
    0.225 mm from the neighbour pads -- legal at KiCad's 0.2 mm default
    clearance.  Vias keep a Euclidean 0.50 mm distance to every pad
    (ALLPADVIACELLS, applied per net in route_net): a via's 0.30 mm annulus
    would otherwise clip a J1 pad placed on the nearest free cell."""
    ALLPADCELLS.clear()
    ALLPADVIACELLS.clear()
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        # 0.45 trace halo: 0.20 clearance + 0.125 half a 0.25 signal trace,
        # rounded up to the grid; power traces (0.4 wide) still clear by
        # 0.25, signal traces by 0.325, both measured from the pad bounding
        # box which fully contains the pad copper.  The via halo lives
        # separately in ALLPADVIACELLS
        grow = 0.30 if ref == "J1" else 0.45
        for pad in fp.Pads():
            # J1's mounting tabs are big copper islands: the slim 0.30 mm
            # connector-row halo lets a 0.4 mm power trace sit 0.10 mm off
            # the tab edge (Run 17: VBUS vs J1.S1) -- tabs get the standard
            # halo like every other part
            bb = pad.GetBoundingBox()
            if (from_nm(bb.GetWidth()) > 1.5
                    or from_nm(bb.GetHeight()) > 1.5):
                grow_pad = 0.45
            else:
                grow_pad = grow
            # NPTH is drill-only: the hole itself must keep clearance to
            # B copper too (run 18b: 4x hole_clearance, VBUS at 0.225)
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                grow_pad = 0.70
            cells = pad_cells(pad, grow_pad)
            ALLPADCELLS.append((ref, pad.GetNumber(), cells))
            ALLPADVIACELLS.append((ref, pad.GetNumber(),
                                   via_block_cells(pad)))
            for c in cells:
                blocked[F].add(c)
                FIXED[F].add(c)
            # NPTH too: a mounting pin's hole severs any trace it crosses
            # (the drill removes the copper -- Run 17's IO3 escape crossed
            # J1's locating pins at 0.0 mm gap, 8x hole_clearance)
            if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH,
                                      pcbnew.PAD_ATTRIB_NPTH):
                for c in cells:
                    blocked[B].add(c)
                    FIXED[B].add(c)


def astar(start, goals, hard, no_via=frozenset()):
    """A* over (ix, iy, layer); goals = set of triples. start = (ix,iy,F).
    layer changes are refused on `no_via` cells (pad centres -- the via's
    drill would land inside the pad / co-locate with its hole)."""
    import heapq
    bias = F_BIAS.get(_cur_net[0], 0.0)
    vc = via_cost_for(_cur_net[0])
    pen = PENALTY[0]            # soft cost: cross power clearance only when
                                # no detour pays off (PEN_W per cell)
    gx = min(g[0] for g in goals)
    gy = min(g[1] for g in goals)   # weak heuristic, fine at this size

    def h(a):
        return abs(a[0] - gx) + abs(a[1] - gy)

    start = (start[0], start[1], F)
    pq = [(h(start), 0.0, start)]
    came = {start: None}
    cost = {start: 0.0}
    while pq:
        _, c, cur = heapq.heappop(pq)
        if cur in goals:
            path = []
            while cur:
                path.append(cur)
                cur = came[cur]
            return path[::-1]
        x, y, l = cur
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_, ny_ = x + dx, y + dy
            if 0 <= nx_ < NX and 0 <= ny_ < NY \
                    and (nx_, ny_, l) not in hard:
                n = (nx_, ny_, l)
                nc = c + 1.0 + (bias if l == F else 0.0) \
                    + (PEN_W if n in pen else 0.0)
                if n not in cost or nc < cost[n]:
                    cost[n] = nc
                    came[n] = cur
                    heapq.heappush(pq, (nc + h(n), nc, n))
        nl = 1 - l
        if (x, y) not in no_via and (x, y, nl) not in hard:
            n = (x, y, nl)
            nc = c + vc
            if n not in cost or nc < cost[n]:
                cost[n] = nc
                came[n] = cur
                heapq.heappush(pq, (nc + h(n), nc, n))
    return None


def net_pads(board, name, pins):
    """pad objects for a net's pins -- plus every pad tied to the net
    outside the netlist (J1's parallel contacts, SW_PUSH_6mm's duplicate
    "1"/"2" pads, U1's EPAD copies -- all netted in build_board): the
    router must treat them as its own pads, or their halos would wall in
    the mapped pad and they would never receive copper.  Run 37 routed EN
    straight through SW2's unnetted pad-1 twin because the twin's halo
    keyed under the same ("SW2","1") entry as the netlisted pad."""
    out = []
    item = NETITEMS.get(name)
    code = item.GetNetCode() if item is not None else 0
    if code:
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if pad.GetNetCode() == code:
                    out.append(pad)
    for ref, pin in pins:
        pad = get_pad(board, ref, pin)
        if pad is None or any(p is pad for p in out):
            continue
        out.append(pad)
    return out


def route_net(board, name, pins, log, jitter=None):
    pads = net_pads(board, name, pins)
    if len(pads) < 2:
        return True
    net_item = NETITEMS[name]
    ATTEMPTS[name] = ATTEMPTS.get(name, 0) + 1
    width = POWER_NETS.get(name, SIGNAL_W)
    margin = 2 if name in POWER_NETS else 1
    my_cells = {(cell_of(*pad_xy(p)) + (F,)) for p in pads}
    my_cells |= {(cell_of(*pad_xy(p)) + (B,)) for p in pads
                 if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH}
    # the net's own clearance halos are routable for itself (same-net copper
    # may fill the pad keep-out); foreign pads' halos stay blocked -- and
    # cells that sit inside a FOREIGN pad's halo are subtracted from `own`,
    # otherwise a trace could enter the neighbour's clearance zone where the
    # two halos overlap (source of most shorting_items)
    mine = {(p.GetParentFootprint().GetReference(), p.GetNumber())
            for p in pads}
    own, foreign = set(), set()
    for ref, num, cells in ALLPADCELLS:
        if (ref, num) in mine:
            own |= cells
        else:
            foreign |= cells
    own -= foreign
    # vias refuse: own pad centres (drill in the pad) and every foreign
    # pad's Euclidean 0.50 mm halo (a 0.30 mm via annulus must keep 0.20 mm
    # clearance to foreign copper -- J1's slim 0.30 mm trace halo alone
    # would let a via land 0.05 mm off its pads)
    no_via = {(cell_of(*pad_xy(p))) for p in pads}
    for ref, num, cells in ALLPADVIACELLS:
        if (ref, num) not in mine:
            no_via |= cells
    # own PTH pads too: hole-to-hole is net-blind, a via landing inside the
    # own pad's halo overlaps the pad's drill (hole_to_hole DRC)
    for p in pads:
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            no_via |= via_block_cells(p)
    # and vias must clear foreign TRACK copper: 0.30 annulus + 0.20
    # clearance + 0.125 half a trace = 0.625 mm centre distance.  Without
    # this a via could land 0.559 mm from a diagonal track centre -- a
    # 0.134 mm edge clearance, exactly the shorting class of DRC finding
    for other, cells in TRACKCELLS.items():
        if other == name:
            continue
        for (cx, cy, _l) in cells:
            for dx, dy in VIA_DISC:
                no_via.add((cx + dx, cy + dy))
    # and clear of the antenna keepout even in the escape corridor (run 29:
    # an ADC_S3 via at 29.25 pushed 0.05 mm of copper into the zone)
    no_via |= ANT_VIA_BLOCK
    # and 0.5 mm copper-to-board-edge (run 37: EN via at x 0.75 -> 0.45 mm)
    no_via |= EDGE_VIA_BLOCK
    # centreline clearance for POWER nets: dilate every foreign track by
    # half-own + 0.20 + half-foreign, same layer only (F copper cannot
    # conflict with B).  Signals skip this -- a power track's 5x5 mark halo
    # already spaces them 0.75 mm apart.  The dil cells are a COST, not a
    # wall (PENALTY): run 18 made them hard and 3V3's legal re-route walled
    # RING_A/S1_XOR into tiny pockets.  Cells inside our own pad halo stay
    # unpenalised so fan-outs keep their normal cost.
    dil = set()
    if name in POWER_NETS:
        for other, cells in TRACKCELLS.items():
            if other == name:
                continue
            disc = PW_PW_DISC if other in POWER_NETS else SIG_PW_DISC
            for (cx, cy, l) in cells:
                for dx, dy in disc:
                    dil.add((cx + dx, cy + dy, l))
        PENALTY[0] = {(cx, cy, l) for (cx, cy, l) in dil
                      if (cx, cy) not in own}
    jit = jitter or {}
    _cur_net[0] = name
    net_marks.setdefault(name, set())

    def openness(c):
        x, y = c[0], c[1]
        return sum(1 for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                   if (x + dx, y + dy) not in blocked[F]
                   and (x + dx, y + dy) not in blocked[B])

    # seed from the pad with the most open neighbourhood: a set.pop() seed
    # can be the one pad sealed in a pocket (runs 20-23: VREF's R10.2 island
    # seeded the tree and every later astar died against its wall, while
    # R15.2's side was wide open all along)
    start = max(my_cells, key=lambda c: (openness(c), -jit.get(c, 0.0)))
    tree = {start}
    remaining = set(my_cells)
    remaining.discard(start)
    stuck = set()
    while remaining - stuck:
        best = min(remaining - stuck,
                   key=lambda c: min(abs(c[0] - t[0]) +
                                     abs(c[1] - t[1]) for t in tree)
                   + jit.get(c, 0.0))
        goals = set(tree)
        hard = set()
        for l in (F, B):
            for (cx, cy) in blocked[l]:
                hard.add((cx, cy, l))
        for (cx, cy) in own:
            for l in (F, B):
                # same-net copper may fill the own clearance zone -- but a
                # cell a FOREIGN net's track claims (its 3x3 mark halo can
                # reach into our pad halo) stays blocked, otherwise the new
                # track corner-touches the foreign copper there
                if cell_owners.get((cx, cy, l), set()) - {name}:
                    continue
                # guard-ring band cells never release (except to GND, whose
                # ring this is): run 18b put a TIA_IN via 0.50 mm off the
                # ring centreline and into its copper
                if l == F and (cx, cy) in RING_BAND and name != "GND":
                    continue
                hard.discard((cx, cy, l))
        path = astar(best, goals, hard, no_via)
        if path is None:
            # this pad's pocket is sealed against the current tree; leave
            # it and grow elsewhere -- later connections may open a way in
            stuck.add(best)
            continue
        tree.add(best)
        remaining.discard(best)
        prev = None
        for (ix, iy, l) in path:
            if prev is not None:
                if prev[2] != l:    # layer change -> via
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(vec(ix * GRID, iy * GRID))
                    v.SetWidth(mm(VIA_PAD))
                    v.SetDrill(mm(VIA_DRILL))
                    v.SetNetCode(net_item.GetNetCode())
                    board.Add(v)
                    net_copper.setdefault(name, []).append(v)
                    for cc in (prev, (ix, iy, l)):
                        mark_via(cc[0], cc[1])
                    # the via joins both layers at this cell
                    tree.add((ix, iy, F))
                    tree.add((ix, iy, B))
                else:
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(vec(prev[0] * GRID, prev[1] * GRID))
                    t.SetEnd(vec(ix * GRID, iy * GRID))
                    t.SetWidth(mm(width))
                    t.SetLayer(pcbnew.F_Cu if l == F else pcbnew.B_Cu)
                    t.SetNetCode(net_item.GetNetCode())
                    board.Add(t)
                    net_copper.setdefault(name, []).append(t)
                    mark_disc(ix, iy, l, margin)
                    TRACKCELLS.setdefault(name, set()).add((ix, iy, l))
                    tree.add((ix, iy, l))
            prev = (ix, iy, l)
        stuck.clear()   # tree moved; give sealed pads another chance
    if remaining:
        log(f"  !! route failed: {name}: {len(remaining)} pads sealed "
            f"(last tried cell {best})")
        _fail_cell[name] = best
        _cur_net[0] = None
        rip_net(board, name)    # drop this attempt's partial copper
        return False
    # stubs: pad centre -> nearest committed grid cell on F.Cu
    for p in pads:
        px, py = pad_xy(p)
        ix, iy = cell_of(px, py)
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(vec(px, py))
        t.SetEnd(vec(ix * GRID, iy * GRID))
        t.SetWidth(mm(width))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNetCode(net_item.GetNetCode())
        board.Add(t)
        net_copper.setdefault(name, []).append(t)
        TRACKCELLS.setdefault(name, set()).add((ix, iy, F))
    _fail_cell.pop(name, None)
    _cur_net[0] = None
    return True


def rip_net(board, name):
    """remove all copper of one routed net and free the cells it marked;
    a cell is only released when NO other net still claims it -- halo
    overlaps would otherwise free cells another net's copper sits on"""
    for t in net_copper.pop(name, []):
        board.Remove(t)
    TRACKCELLS.pop(name, None)
    for key in net_marks.pop(name, set()):
        owners = cell_owners.get(key)
        if owners is None:
            if (key[0], key[1]) not in FIXED[key[2]]:
                blocked[key[2]].discard((key[0], key[1]))
            continue
        owners.discard(name)
        if not owners:
            cell_owners.pop(key)
            if (key[0], key[1]) not in FIXED[key[2]]:
                blocked[key[2]].discard((key[0], key[1]))


def wall_owners(pads, routed, fail_cell=None, skip=frozenset()):
    """Dijkstra from one pad to the nearest other pad, paying 1 per blocked
    cell owned by a routed net (rippable) and 8 per other blocked cell (pad
    halos, ring reserve -- not rippable); returns the routed nets that own
    the crossed walls (the miners to rip up) -- empty set means a free path
    already exists, None means sealed at any price.  fail_cell pins the
    start to the pad cell whose astar just failed: the sealed pocket lives
    around THAT pad, while sorted(goals)[0] is often an already-connected
    pad on the far side of the board whose pair path crosses nothing
    relevant (run 19 kept ripping J2-area nets for a sealed R2.1).  `skip`
    names nets that may NOT be mined -- their marks vanish from rip_w, so
    their cells fall into `impassable` and the miner treats them as walls
    (route_all passes the round's rescued nets here: runs 20-23 lost
    rip-up saves again within a few rounds because the next failing net
    was allowed to rip the net that had just been rescued)"""
    own, foreign = set(), set()
    mine = {(p.GetParentFootprint().GetReference(), p.GetNumber())
            for p in pads}
    for ref, num, cells in ALLPADCELLS:
        if (ref, num) in mine:
            own |= cells
        else:
            foreign |= cells
    own -= foreign
    goals = {(cell_of(*pad_xy(p)) + (F,)) for p in pads}
    hard = set()
    for l in (F, B):
        for (cx, cy) in blocked[l]:
            hard.add((cx, cy, l))
    for (cx, cy) in own:
        hard.discard((cx, cy, F))
        hard.discard((cx, cy, B))
    marks = set()
    for nm in routed:
        if nm in skip:
            continue    # rescued nets are walls, not pay-dirt (see below)
        marks |= net_marks.get(nm, set())
    rip_w = {(c[0], c[1], c[2]) for c in marks}
    # cells the real route can never occupy: blocked, not rippable (no
    # mark) and not one of this net's own pad halos -- foreign pad halos,
    # antenna keep-out, guard-ring reserve.  The miner search must respect
    # them, otherwise it "finds" corridors that only exist by crossing a
    # neighbour's clearance zone
    impassable = set()
    for l2 in (F, B):
        for (cx2, cy2) in blocked[l2]:
            if (cx2, cy2, l2) not in rip_w and (cx2, cy2) not in own:
                impassable.add((cx2, cy2, l2))
    start = fail_cell if fail_cell is not None else sorted(goals)[0]
    INF = 1 << 30
    dist = {start: 0}
    parent = {}
    pq = [(0, start)]
    hit = None
    while pq:
        d, cur = heapq.heappop(pq)
        if d > dist.get(cur, INF):
            continue
        if cur in goals and cur != start:
            hit = cur
            break
        cx, cy, l = cur
        for n in ((cx + 1, cy, l), (cx - 1, cy, l), (cx, cy + 1, l),
                  (cx, cy - 1, l), (cx, cy, 1 - l)):
            if not (0 <= n[0] < NX and 0 <= n[1] < NY) or n in impassable:
                continue
            # the 8 is load-bearing even for FREE cells: wall_owners has no
            # no_via context (its layer swap is ungated), so a "free" path
            # it finds is often impossible for astar -- pricing free cells
            # at 0 (run 35) made the miner report such phantom paths and
            # the rescue loop never ripped anything again (37/47).  the
            # overprice biases the miner towards rips, which open real
            # paths, over jitter retries against phantom corridors
            w = 1 if n in rip_w else 8
            nd = d + w
            if nd < dist.get(n, INF):
                dist[n] = nd
                parent[n] = cur
                heapq.heappush(pq, (nd, n))
    if hit is None:
        return None     # sealed, no path at any price
    walls, cur = set(), hit
    while cur != start:
        if cur in hard:
            walls.add(cur)
        cur = parent[cur]
    owners = set()
    for nm, ms in net_marks.items():
        if nm in routed and nm not in skip and ms & walls:
            owners.add(nm)
    return owners


def reserve_antenna():
    """no copper on ANY layer under the module's antenna section (Espressif
    hardware design guidelines); pad-column escapes at x 10.0..10.75 and
    x 29.0..30.0 stay open so the top-row pads can still leave downwards"""
    ix1, iy1 = cell_of(11.0, 0.5)
    ix2, iy2 = cell_of(29.0, 13.9)
    for ix in range(ix1, ix2 + 1):
        for iy in range(iy1, iy2 + 1):
            blocked[F].add((ix, iy))
            blocked[B].add((ix, iy))
            FIXED[F].add((ix, iy))
            FIXED[B].add((ix, iy))
    # the footprint's own keepout zone (board-space x 11..29, y 3.25..9.75)
    # also bans VIAS from the corridor columns a track could still use --
    # see the ANT_VIA_BLOCK comment for the geometry
    for ix in (116, 117):
        for iy in range(12, 41):
            ANT_VIA_BLOCK.add((ix, iy))


def reserve_edge():
    """KiCad's default copper-to-edge clearance is 0.5mm -- keep a three-cell
    band along all four board edges free on both layers.  Three, not two:
    a track centred 0.5 mm off the edge still has its copper edge at
    0.375 mm -- DRC wants 0.5 mm measured to the copper, not the centre"""
    for ix in range(NX):
        for iy in range(NY):
            if ix < 3 or ix > NX - 4 or iy < 3 or iy > NY - 4:
                blocked[F].add((ix, iy))
                blocked[B].add((ix, iy))
                FIXED[F].add((ix, iy))
                FIXED[B].add((ix, iy))


def route_all(board, nets, log):
    block_pads(board)
    reserve_antenna()
    reserve_edge()
    reserve_ring()
    order = [n for n in nets
             if n != "GND" and not n.startswith("unconnected-")]

    def span(name):
        pts = []
        for ref, pin in nets[name]:
            pad = get_pad(board, ref, pin)
            if pad is not None:
                pts.append(pad_xy(pad))
        if not pts:
            return 0.0
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    # J1-local nets claim the corridor above J1's pad row first, then power,
    # then the rest shortest-first; long nets pay an F.Cu step penalty and
    # drop to B.Cu, keeping the front layer open
    spans = {n: span(n) for n in order}
    F_BIAS.clear()
    for n in order:
        if spans[n] >= F_BIAS_MIN_SPAN:
            F_BIAS[n] = F_BIAS_COST
    # escape-zone-first: the U1 east pad column (pads 36-40, x 28.75) has
    # ONE B.Cu escape corridor at x 29.0..30.3 -- F.Cu is sealed by C14's
    # GND halo and the antenna reserve.  Four of its nets need four parallel
    # 1.27-mm lanes (y 15.75/14.5/13.25/12.0); runs 20-23 lost ADC_S2's
    # U1.39 to LED_A (routed first on smaller span, its B.Cu vertical at
    # x 30.5 sat on y 12.0) 30+ rip-up rounds in a row.  So nets owning a
    # pad in that strip route as their own tier, before the loose mid-span
    # nets mine the corridor.  (A general static slot metric degenerated:
    # 38/47 nets scored slot=0 on this dense board -- useless.)
    ez = set()
    for n in order:
        if n in J1_LOCAL or n in POWER_NETS or n in CRITICAL_NETS:
            continue
        for ref, pin in nets[n]:
            pad = get_pad(board, ref, pin)
            if pad is None:
                continue
            px, py = pad_xy(pad)
            if 28.0 <= px <= 30.5 and 9.5 <= py <= 16.0:
                ez.add(n)
                break
    log(f"  escape-zone nets: {sorted(ez, key=lambda n: spans[n])}")
    # 3V3 stays at the power tier: routing it first (runs 34/35) merges its
    # six flood islands into one 27-pad margin-2 tree on the virgin board,
    # but that tree then fences eight signal nets into their pockets
    # (39/47 and 37/47).  At tier 1 it fails against the J1-local marks and
    # the rescue loop trades it away -- the 2-layer ceiling this design
    # hits either way
    order.sort(key=lambda n: (0 if n in J1_LOCAL else
                              1 if n in POWER_NETS else
                              (2 if n in POCKET_NETS else
                               (3 if n in CRITICAL_NETS else
                                (4 if n in ez else 5))),
                              spans[n]))
    routed, failed = set(), []
    for i, name in enumerate(order):
        if route_net(board, name, nets[name], log):
            routed.add(name)
        else:
            failed.append(name)
        if (i + 1) % 10 == 0:
            log(f"  routed {i + 1}/{len(order)}")
    log(f"  routed {len(order)} nets, failed {len(failed)}: {failed}")

    # rip-up rounds: free the corridors a failed net needs by ripping the
    # nets that mined them, then re-route everything that lost its copper
    def jitter_for(name, pads):
        # deterministic per-attempt pad-order jitter: ATTEMPTS counts every
        # route_net call, so each retry grows its tree in a different pad
        # order and explores a different corridor instead of re-mining the
        # exact path it just lost -- the churn that never converged
        k = ATTEMPTS.get(name, 0)
        # 0.003 * 0..996 = up to ~3 cells of order jitter: enough to pick a
        # different corridor on retry, too small to outweigh real distance
        # ordering (0.01 let jitter override the nearest-pad choice and the
        # tree mined ever longer detours -- the Run 14/15 churn)
        seed = [0.003 * ((k * 13 + j * 7919) % 997)
                for j in range(len(pads) + 3)]
        return {c: seed[i % len(seed)] for i, c in
                enumerate(sorted({(cell_of(*pad_xy(p)) + (F,))
                                  for p in pads}))}

    def order_jitter(name, pads, mode):
        # rank pads by how much free board they still command: free cells
        # within Chebyshev radius 4 of the pad centre, both layers.  tight
        # connects the most-constrained pad first (grab the pocket while
        # it is still open), open the least-constrained first.  The
        # -100-per-rank jitter strictly overrides route_net's
        # nearest-to-tree choice, forcing this exact connection order --
        # the diag replay on the run-28 board showed plain, tight and
        # open each reviving nets the other two could not
        mine = {(p.GetParentFootprint().GetReference(), p.GetNumber())
                for p in pads}
        own_c, foreign = set(), set()
        for ref, num, cells in ALLPADCELLS:
            (own_c if (ref, num) in mine else foreign).update(cells)
        own_c -= foreign
        own_cells = {(c[0], c[1]) for c in own_c}

        def fre(c):
            x, y, l = c
            if (x, y) in blocked[l]:
                if (x, y) not in own_cells:
                    return False
                if cell_owners.get((x, y, l), set()) - {name}:
                    return False
                if l == F and (x, y) in RING_BAND:
                    return False
            return True

        scored = []
        for p in pads:
            cx, cy = cell_of(*pad_xy(p))
            cnt = sum(1 for dx in range(-4, 5) for dy in range(-4, 5)
                      for l in (F, B) if fre((cx + dx, cy + dy, l)))
            scored.append(((cx, cy, F), cnt))
        ranked = sorted(scored, key=lambda t: t[1])
        if mode == "open":
            ranked.reverse()
        return {cell: -(len(ranked) - k) * 100.0
                for k, (cell, _cnt) in enumerate(ranked)}

    # nets rescued in a rip-up round are protected from later mining FOR A
    # FEW ROUNDS: wall churn that re-rips last round's save kept runs 20-23
    # cycling, but run 25 proved PERMANENT protection deadlocks the board
    # (rescued walls became unmineable -> wall_owners None forever -> the
    # same 8 nets failed identically from round 20 on).  Three rounds of
    # immunity gives each save time to be load-bearing, then the board is
    # rip-up-able again.  The ONE exception: CRITICAL_NETS (VREF) keep their
    # protection forever -- run 26 routed VREF's first pass cleanly (tier 2)
    # and still lost it when a later round's wall_owners mined it away, and
    # its re-route can never do better (the diag flood on the run-26 final
    # board shows its SE reach ends at x 43 once 3V3's B-band + VREFD/S2IN
    # solidify).  One thin protected net is not the 8-net barricade that
    # deadlocked run 25
    rescued = {}
    for rnd in range(1, 31):
        if not failed:
            break
        log(f"  rip-up round {rnd}: {len(failed)} failed")
        ripped, still = [], []
        # hardest first: the big-span nets (VREF, ADC_*) need the most room
        # and lose every land-grab against short nets processed before them
        # (the old alphabetical order made ADC_S2 rip VREF's fresh walls)
        # (the first cut of the CRITICAL exception wrote the filter INSIDE
        # the rescued-items comprehension, which only sees nets that have
        # already been rescued -- so VREF stayed rippable until its own
        # first save, and run 27's round 1 tore it up again)
        skip = {n for n, r in rescued.items() if rnd - r < 3}
        # pocket nets are one-shot: they route early against a near-empty
        # board, and once torn down their pads' pockets are fenced by
        # unrippable foreign pad halos, so no rescue order ever brings
        # them back -- run 30 ripped S1_XOR 29 times (each rescue pass
        # found its fresh marks as a cheap wall) and it never came back,
        # while the constant tearing cost five other nets their routes
        # 3V3 must stay mineable: protecting it (runs 34/35) froze eight
        # signal nets out of the corridors its tree occupies -- the rescue
        # loop trading 3V3's copper away is what kept those nets alive
        skip |= CRITICAL_NETS | POCKET_NETS
        for name in sorted(failed, key=lambda n: -spans[n]):
            rip_net(board, name)    # clear any partial copper from earlier
            pads = net_pads(board, name, nets[name])
            owners = wall_owners(pads, routed,
                                 fail_cell=_fail_cell.get(name),
                                 skip=skip)
            # run 21 tried protecting POWER_NETS from signal rips here --
            # 40/47, WORSE than run 20's 43/47: a jitter retry is far weaker
            # than ripping the wall, and the sealed pockets the signals were
            # jitter-retrying against were often 3V3's own re-route debris
            if owners is None:
                log(f"    {name}: sealed at any price, jitter retry")
            elif owners:
                for w in sorted(owners):
                    rip_net(board, w)
                    routed.discard(w)
                    ripped.append(w)
                log(f"    {name}: ripped {sorted(owners)}")
            else:
                log(f"    {name}: free path exists, jitter retry")
            ok = route_net(board, name, nets[name], log,
                           jitter_for(name, pads))
            if ok:
                routed.add(name)
                rescued[name] = rnd     # failed before: protect this save
            else:
                still.append(name)
        # re-route the ripped nets in the same tier order as the first pass:
        # in rip order the short cluster nets (VREFD, S2IN) always come last
        # and find every corridor they need re-mined by the big nets that
        # were ripped before them -- the churn that never converged
        rip_set = sorted({w for w in ripped if w not in routed},
                         key=lambda n: (0 if n in J1_LOCAL else
                                        1 if n in POWER_NETS else
                                        (2 if n in POCKET_NETS else 3),
                                        spans[n]))
        for w in rip_set:
            wpads = net_pads(board, w, nets[w])
            if route_net(board, w, nets[w], log, jitter_for(w, wpads)):
                routed.add(w)
            else:
                still.append(w)
        failed = sorted(set(still))
        log(f"  after round {rnd}: {len(failed)} failed {failed}")

    # final plain pass: the rip-up rounds always re-route with jitter_for's
    # ATTEMPTS-cycled seeds, which can lock a net into the same failing
    # connection order round after round.  One clean jitter-free attempt on
    # the final board breaks the pattern -- on the run-28 final board 3V3,
    # ADC_S2 and ADC_S3 all routed plain where their seeded attempts had
    # failed (diag probe on a throwaway copy of that run's board).  Failures
    # rip their own partial copper, so this pass can only shrink `failed`
    if failed:
        log(f"  plain pass on {len(failed)} failed: {failed}")
        revived = []
        for name in sorted(failed, key=lambda n: spans[n]):
            if route_net(board, name, nets[name], log):
                routed.add(name)
                revived.append(name)
        if revived:
            failed = [n for n in failed if n not in revived]
            log(f"  plain pass routed {revived}, "
                f"{len(failed)} still failed")

    # tight/open passes: plain is only one of the connection orderings
    # that can crack a stubborn net (diag replay on the run-28 board:
    # 3V3 died tight-first but routed plain AND open-first; on other
    # boards the reverse).  Failures rip their own copper, so these
    # passes can only shrink `failed`
    for mode in ("tight", "open"):
        if not failed:
            break
        log(f"  {mode}-first pass on {len(failed)} failed: {failed}")
        revived = []
        for name in sorted(failed, key=lambda n: spans[n]):
            jit = order_jitter(name, net_pads(board, name, nets[name]),
                               mode)
            if route_net(board, name, nets[name], log, jit):
                routed.add(name)
                revived.append(name)
        if revived:
            failed = [n for n in failed if n not in revived]
            log(f"  {mode}-first routed {revived}, "
                f"{len(failed)} still failed")

    log(f"  FINAL: routed {len(routed)}/{len(order)}, failed {len(failed)}: "
        f"{failed}")
    return failed


# ---------------------------------------------------------------------------
# phase 5: guard ring, pours, stitching, fill
# ---------------------------------------------------------------------------

RING = (32.0, 2.0, 54.5, 14.0)      # x1 32.0: leaves C14's pads a 0.43 gap
                                    # to the F.Cu band; still guards D4/D5
                                    # y2 14.0: U5/U6 (rot 90) north pads reach
                                    # up to y 14.555, so the south-edge copper
                                    # (y2+0.25) must stay <= 14.355 -- at 14.5
                                    # the run-18b ring overlapped U6.10 and
                                    # bridged 11 pad masks; C12 moved north to
                                    # 12.6, so its pads (top edge 13.225) clear
                                    # the north-edge copper (y2-0.25 = 13.75)
                                    # by 0.525 without the old 0.025 squeeze


def reserve_ring():
    """block the guard-ring band on F.Cu BEFORE routing: signal traces may
    only cross the ring on B.Cu (the F.Cu band itself carries GND later)"""
    x1, y1, x2, y2 = RING
    edges = (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)),
             ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1)))
    for (ax, ay), (bx, by) in edges:
        n = max(1, int(round(max(abs(bx - ax), abs(by - ay)) / GRID)))
        for k in range(n + 1):
            x = ax + (bx - ax) * k / n
            y = ay + (by - ay) * k / n
            ix, iy = cell_of(x, y)
            RING_BAND.add((ix, iy))
            mark_disc(ix, iy, F, 3)     # 0.75 mm band each side of centre


def fix_ring_net(path, log):
    """Post-save repair for the ring-net flip documented in add_guard_ring:
    rewrite the four long ring segments' (net "...") to GND directly in the
    saved text, then re-read and verify 4/4 or abort.  Zero patched segments
    is fine -- that just means this build didn't flip."""
    x1, y1, x2, y2 = RING
    edges = {frozenset(((x1, y1), (x2, y1))),
             frozenset(((x2, y1), (x2, y2))),
             frozenset(((x2, y2), (x1, y2))),
             frozenset(((x1, y2), (x1, y1)))}
    seg = re.compile(r'\(segment\s*\(start ([-\d.]+) ([-\d.]+)\)\s*'
                     r'\(end ([-\d.]+) ([-\d.]+)\)\s*\(width ([-\d.]+)\)'
                     r'\s*\(layer "F\.Cu"\)\s*\(net "([^"]+)"\)')

    def is_ring(wd, sx, sy, ex, ey):
        if abs(float(wd) - RING_W) > 1e-6:
            return False
        return frozenset(((float(sx), float(sy)),
                          (float(ex), float(ey)))) in edges

    txt = open(path).read()
    patched = 0
    for m in seg.finditer(txt):
        sx, sy, ex, ey, wd, net = m.groups()
        if is_ring(wd, sx, sy, ex, ey) and net != "GND":
            patched += 1

    def sub(m):
        sx, sy, ex, ey, wd, net = m.groups()
        if is_ring(wd, sx, sy, ex, ey) and net != "GND":
            return m.group(0).replace(f'(net "{net}")', '(net "GND")')
        return m.group(0)

    open(path, "w").write(seg.sub(sub, txt))
    ok = 0
    for m in seg.finditer(open(path).read()):
        sx, sy, ex, ey, wd, net = m.groups()
        if is_ring(wd, sx, sy, ex, ey) and net == "GND":
            ok += 1
    if ok != 4:
        raise SystemExit(f"ring-net fixup failed: {ok}/4 ring segments GND "
                         f"(pre-scan: {patched} flipped)")
    log(f"  ring-net fixup: 4 ring segments verified GND ({patched} patched)")


def add_guard_ring(board, log):
    gnd = NETITEMS["GND"]
    x1, y1, x2, y2 = RING
    corners = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
    for (ax, ay), (bx, by) in zip(corners, corners[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(vec(ax, ay))
        t.SetEnd(vec(bx, by))
        t.SetWidth(mm(RING_W))
        t.SetLayer(pcbnew.F_Cu)
        # These four long segments flip to a foreign net inside SaveBoard
        # (run 17: S3IN2, run 29: ADC_S3, runs 37-39: S3TIA -- deterministic
        # per build, never the same net twice across code versions).  Three
        # mechanisms were tested and falsified: SetNet(pointer) dangle
        # (SetNetCode changed nothing), GC of the SWIG proxies (holding
        # references in net_copper/KEEPER changed nothing, and an isolated
        # dropped-proxy probe saved correctly), and the net-code position of
        # GND (creating GND first, at code 1, changed nothing).  In memory
        # every read says GND right up to the save, and a second save keeps
        # the flipped name -- so the saved text is repaired post-hoc by
        # fix_ring_net() with a hard 4/4 verification.
        t.SetNetCode(gnd.GetNetCode())
        board.Add(t)
        net_copper.setdefault("GND", []).append(t)
    log(f"  guard ring {x1},{y1}..{x2},{y2} (F.Cu, {RING_W} mm, GND)")


def add_zones(board, log):
    gnd = NETITEMS["GND"]
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        o = z.Outline()
        idx = o.NewOutline()
        for (x, y) in ((0.5, 0.5), (BOARD_W - 0.5, 0.5),
                       (BOARD_W - 0.5, BOARD_H - 0.5), (0.5, BOARD_H - 0.5)):
            o.Append(mm(x), mm(y), idx, -1)
        # int form, not SetNet(pointer): SaveBoard's net-table rebuild
        # dangles pointer-bound items (see add_guard_ring)
        z.SetNetCode(gnd.GetNetCode())
        z.SetLocalClearance(mm(0.30))
        z.SetMinThickness(mm(0.20))
        # FULL (= solid) instead of thermal spokes: run 17's fills starved
        # 21 pad connections into starved_thermal errors, and spoke-less
        # solid ties also remove the isolated_copper island class
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetMinIslandArea(mm(2.0) * mm(2.0))
        board.Add(z)
        KEEPER.append(z)
    log("  GND pours added (F.Cu + B.Cu, prio 0)")


def add_stitching(board, log):
    gnd = NETITEMS["GND"]

    def via(x, y):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(vec(x, y))
        v.SetWidth(mm(VIA_PAD))
        v.SetDrill(mm(VIA_DRILL))
        # int form, not SetNet(pointer): SaveBoard's net-table rebuild
        # dangles pointer-bound items (see add_guard_ring)
        v.SetNetCode(gnd.GetNetCode())
        board.Add(v)
        # keep alive like the ring (see add_guard_ring); stitching runs
        # after its own forbid map is built, so this cannot feed back
        net_copper.setdefault("GND", []).append(v)

    # no-go map for a 0.60 mm GND stitching via: every pad's Euclidean
    # 0.50 mm via halo, a disc around every routed track centreline
    # (0.30 annulus + 0.20 clearance + 0.20 half a power track = 0.70 mm)
    # and a disc around every routed via (0.30 + 0.20 + 0.30 = 0.80 mm).
    # Run 17 dropped its star cluster and grid blind: 20 shorting_items.
    forbid = set()
    for _ref, _num, cells in ALLPADVIACELLS:
        forbid |= cells
    t_disc = tuple((dx, dy) for dx in range(-3, 4) for dy in range(-3, 4)
                   if dx * dx + dy * dy <= 7)    # min free 0.75 >= 0.70
    v_disc = tuple((dx, dy) for dx in range(-4, 5) for dy in range(-4, 5)
                   if dx * dx + dy * dy <= 10)   # min free 0.90 >= 0.80
    for cells in TRACKCELLS.values():
        for (cx, cy, _l) in cells:
            for dx, dy in t_disc:
                forbid.add((cx + dx, cy + dy))
    for items in net_copper.values():
        for it in items:
            if not isinstance(it, pcbnew.PCB_VIA):
                continue
            vx, vy = cell_of(pcbnew.ToMM(it.GetPosition().x),
                             pcbnew.ToMM(it.GetPosition().y))
            for dx, dy in v_disc:
                forbid.add((vx + dx, vy + dy))

    def free(x, y):
        ix, iy = cell_of(x, y)
        return ((ix, iy) not in forbid
                and (ix, iy) not in blocked[F]
                and (ix, iy) not in blocked[B])

    # star via cluster at the TIA (S3 area return path) -- only where the
    # no-go map allows; the ring interior is allowed now, reserve_ring's
    # blocked[F] band already fences the ring copper itself
    star = [(x, y) for (x, y) in ((40.0, 8.0), (40.0, 10.0), (40.0, 12.0))
            if free(x, y)]
    for (x, y) in star:
        via(x, y)
    log(f"  star via cluster: {len(star)}/3 placed (S3 GND return)")
    n = len(star)
    for gx in range(6, int(BOARD_W) - 5, 7):
        for gy in range(6, int(BOARD_H) - 5, 7):
            x, y = float(gx) + 0.5, float(gy) + 0.5
            if free(x, y):
                via(x, y)
                n += 1
    log(f"  {n} GND stitching vias")


def fill_zones(board, log):
    filler = pcbnew.ZONE_FILLER(board)
    zones = list(board.Zones())
    ok = filler.Fill(zones)
    log(f"  zone fill: {ok}, {len(zones)} zones")


# ---------------------------------------------------------------------------
# phase 6: silkscreen
# ---------------------------------------------------------------------------

def add_silkscreen(board, log):
    # run 17: 69 silk_over_copper + 57 silk_overlap + 5 silk_edge warnings,
    # nearly all library-default 1.0 mm Reference fields sitting on pads or
    # on each other.  Place every Reference on a free spot near its part,
    # hide the Values, and route the manual labels through the same
    # free-spot search.
    occupied = set()                    # (ix, iy) cells no silk may enter
    for cells in TRACKCELLS.values():
        occupied |= {(cx, cy) for (cx, cy, _l) in cells}
    for _ref, _num, cells in ALLPADCELLS:
        occupied |= cells
    ring_band = set()
    x1, y1, x2, y2 = RING               # silk must not cross the ring band
    for (ax, ay), (bx, by) in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)),
                               ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        n = max(1, int(round(max(abs(bx - ax), abs(by - ay)) / GRID)))
        for k in range(n + 1):
            ix, iy = cell_of(ax + (bx - ax) * k / n, ay + (by - ay) * k / n)
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    cell = (ix + dx, iy + dy)
                    occupied.add(cell)
                    ring_band.add(cell)
    # tier-2 occupancy: pads and the ring band only.  Silk over a pad ruins
    # solderability; silk over solder-masked track copper prints fine.
    # Runs <= 36: the tier-1 search failed in dense areas, the fallback
    # parked the reference on its own pads -- 31 pad-touching DRC findings.
    pads_only = set(ring_band)
    for _ref, _num, cells in ALLPADCELLS:
        pads_only |= cells

    placed = []                         # boxes of silk already laid down

    def box_free(s, x, y, size, occ):
        hw = len(s) * size * 0.75 / 2 + 0.10
        hh = size * 0.75 + 0.10
        if not (1.2 + hw < x < BOARD_W - 1.2 - hw
                and 1.2 + hh < y < BOARD_H - 1.2 - hh):
            return False
        cells = set()
        for cx in range(cell_of(x - hw, 0)[0], cell_of(x + hw, 0)[0] + 1):
            for cy in range(cell_of(0, y - hh)[1], cell_of(0, y + hh)[1] + 1):
                cells.add((cx, cy))
        if cells & occ:
            return False
        for (bx1, by1, bx2, by2) in placed:
            if not (x + hw < bx1 or x - hw > bx2
                    or y + hh < by1 or y - hh > by2):
                return False
        return True

    def place(s, x, y, size):
        """nearest free position for text s around the hint (x, y), or None.
        Tier 1 avoids every copper cell within 6 mm of the hint; tier 2
        avoids only pads and the ring band within 12 mm -- silk over
        solder-masked track copper prints fine, over pads does not."""
        for occ, rmax in ((occupied, 6.0), (pads_only, 12.0)):
            r = 0.0
            while r <= rmax:
                cands = [(x, y)] if r == 0 else [
                    (x + ox * r, y + oy * r)
                    for ox in (-1, -0.707, 0, 0.707, 1)
                    for oy in (-1, -0.707, 0, 0.707, 1) if ox or oy]
                for (cx, cy) in cands:
                    if box_free(s, cx, cy, size, occ):
                        return cx, cy
                r += 0.5
        return None

    def txt(s, x, y, size=1.0, bold=False):
        pos = None
        for sz in (size, 0.6):
            pos = place(s, x, y, sz)
            if pos is not None:
                break
        if pos is None:
            log(f"    silk '{s}': no free spot, skipped")
            return
        px, py = pos
        size = sz
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetPosition(vec(px, py))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(vec(size, size))
        t.SetTextThickness(mm(0.15 if not bold else 0.22))
        board.Add(t)
        KEEPER.append(t)
        hw = len(s) * size * 0.75 / 2 + 0.10
        hh = size * 0.75 + 0.10
        placed.append((px - hw, py - hh, px + hw, py + hh))
        if (px, py) != (x, y):
            log(f"    silk '{s}' moved to ({px:.2f},{py:.2f})")

    # References: 0.8 mm, tucked next to their part
    moved = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        f = fp.GetField("Reference")
        f.SetTextThickness(mm(0.15))
        fx, fy = from_nm(f.GetPosition().x), from_nm(f.GetPosition().y)
        pos = None
        for size in (0.8, 0.6):
            f.SetTextSize(vec(size, size))
            pos = place(ref, fx, fy, size)
            if pos is not None:
                break
        if pos is None:
            # last resort: hide rather than park silk on a pad (the old
            # hint fallback did exactly that); CPL + schematic PDF carry
            # the mapping
            f.SetVisible(False)
            log(f"    silk ref {ref}: no free spot, hidden")
            continue
        px, py = pos
        f.SetPosition(vec(px, py))
        hw = len(ref) * size * 0.75 / 2 + 0.10
        hh = size * 0.75 + 0.10
        placed.append((px - hw, py - hh, px + hw, py + hh))
        if (px, py) != (fx, fy):
            moved += 1
        # the Value fields only duplicate the BOM -- hide them
        fp.GetField("Value").SetVisible(False)
    log(f"  references: {moved}/{len(list(board.GetFootprints()))} "
        f"repositioned, values hidden")

    txt("QSSC-ECO EntropyCore", 10.0, 1.4, 1.1, bold=True)
    txt("v0.1-m2a  fork bartman081523", 10.0, 3.0, 0.8)
    txt("S1 RING", 43.5, 30.0, 0.9)
    txt("S2 ZENER", 46.0, 43.4, 0.9)
    txt("S3 SHOT (GUARD)", 43.0, 6.5, 0.9)
    txt("J2 GPIO", 3.2, 5.4, 0.8)
    txt("J3 ANA", 55.0, 5.4, 0.8)
    log("  silkscreen labels added")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    args = set(sys.argv[1:]) or {"route", "zones", "silk", "save"}
    log = lambda s: print(s, flush=True)

    log("parse netlist...")
    parts, nets = parse_netlist(NETLIST)
    log(f"  {len(parts)} parts, {len(nets)} nets")

    log("build board...")
    board = build_board(parts, nets, log)

    if "check" in args:
        log("check overlaps...")
        check_overlaps(board, log)
        return

    if "route" in args:
        log("route...")
        route_all(board, nets, log)
        log("guard ring...")
        add_guard_ring(board, log)
        log("zones...")
        add_zones(board, log)
        log("stitching...")
        add_stitching(board, log)
        log("fill...")
        fill_zones(board, log)

    if "silk" in args:
        add_silkscreen(board, log)

    if "save" in args:
        pcbnew.SaveBoard(OUT_PCB, board)
        log(f"saved {OUT_PCB}")
        fix_ring_net(OUT_PCB, log)


if __name__ == "__main__":
    main()
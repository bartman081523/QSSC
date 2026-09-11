# -*- coding: utf-8 -*-
"""eco_emit.py — s-expr emitters for the QSSC-ECO EntropyCore schematic
generator (gen_eco_sch.py).

Attachment specs used by p2p()/ic_unit() per pin:
    ("L", netname)  -> local label `netname` at the stub end
    ("P", railname) -> power symbol `railname` at the stub end
    ("W",)          -> bare wire stub, no label (joins via collinear wire
                       from another pin of the same part)
    ("N",)          -> wire stub + no-connect flag
"""

import itertools

# deterministic uuids: 7e000000-0000-4000-8000-{n:012x}, n counts up from 1;
# the FIRST call is the root uuid of the sheet.
_counter = itertools.count(1)


def uid():
    return f"7e000000-0000-4000-8000-{next(_counter):012x}"


def root_uuid():
    return "7e000000-0000-4000-8000-000000000001"


def g(v):
    """Compact float formatting: 130.81 -> '130.81', 92.71 -> '92.71',
    60.0 -> '60'."""
    return f"{v:g}"


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------

# geometry record for gen_eco_sch.check_geometry(): every wire segment,
# every label anchor and every power-symbol pin point.
WIRES = []      # (x1, y1, x2, y2)
LABELS = []     # (net, x, y)
POWER_PINS = []  # (name, x, y)  rails + PWR_FLAGs


def wire(x1, y1, x2, y2):
    WIRES.append((x1, y1, x2, y2))
    return (f'\t(wire (pts (xy {g(x1)} {g(y1)}) (xy {g(x2)} {g(y2)}))\n'
            f'\t\t(stroke (width 0) (type default)) (uuid "{uid()}"))\n')


def label(net, x, y):
    LABELS.append((net, x, y))
    return (f'\t(label "{net}" (at {g(x)} {g(y)} 0) (fields_autoplaced yes)\n'
            f'\t\t(effects (font (size 1.27 1.27)) (justify left bottom)) '
            f'(uuid "{uid()}"))\n')


def nc(x, y):
    return (f'\t(no_connect (at {g(x)} {g(y)}) (uuid "{uid()}"))\n')


def text(s, x, y, size=1.27, bold=False):
    b = " bold" if bold else ""
    return (f'\t(text "{s}"\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(at {g(x)} {g(y)} 0)\n'
            f'\t\t(effects (font (size {g(size)} {g(size)}){b}) '
            f'(justify left bottom))\n'
            f'\t\t(uuid "{uid()}")\n'
            f'\t)\n')


def junction(x, y):
    return (f'\t(junction (at {g(x)} {g(y)}) (diameter 0) (color 0 0 0 0)\n'
            f'\t\t(uuid "{uid()}"))\n')


# ---------------------------------------------------------------------------
# power symbols
# ---------------------------------------------------------------------------

_PWR_COUNT = itertools.count(1)


def rail(name, x, y):
    """Power symbol at (x, y). Value text anchors: 3V3/VBUS/PWR_FLAG sit
    above (y-3.175), GND below (y+3.81). Reference hidden."""
    n = next(_PWR_COUNT)
    POWER_PINS.append((name, x, y))
    if name == "GND":
        ref_pos, val_pos = (x, y + 4.445), (x, y + 3.81)
    else:
        ref_pos, val_pos = (x, y + 4.445), (x, y - 3.175)
    _net(name, f"#PWR0{n}.{name}")
    return (
        f'\t(symbol (lib_id "QSSC:{name}") (at {g(x)} {g(y)} 0) (unit 1)\n'
        f'\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
        f'\t\t(uuid "{uid()}")\n'
        f'\t\t(property "Reference" "#PWR0{n}" (at {g(ref_pos[0])} '
        f'{g(ref_pos[1])} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Value" "{name}" (at {g(val_pos[0])} '
        f'{g(val_pos[1])} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27))))\n'
        f'\t\t(property "Footprint" "" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Datasheet" "" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Description" "" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(pin "1" (uuid "{uid()}"))\n'
        f'\t\t(instances\n'
        f'\t\t\t(project "{LIB_PROJECT}"\n'
        f'\t\t\t\t(path "/{root_uuid()}" (reference "#PWR0{n}") (unit 1))\n'
        f'\t\t\t)\n'
        f'\t\t)\n'
        f'\t)\n')


_FLAG_COUNT = itertools.count(1)


def pwr_flag(x, y, net):
    n = next(_FLAG_COUNT)
    POWER_PINS.append(("PWR_FLAG", x, y))
    _net(net, f"#FLG0{n}.1")
    return (
        f'\t(symbol (lib_id "QSSC:PWR_FLAG") (at {g(x)} {g(y)} 0) (unit 1)\n'
        f'\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
        f'\t\t(uuid "{uid()}")\n'
        f'\t\t(property "Reference" "#FLG0{n}" (at {g(x)} {g(y + 4.445)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Value" "PWR_FLAG" (at {g(x)} {g(y - 3.175)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27))))\n'
        f'\t\t(property "Footprint" "" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Datasheet" "~" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(property "Description" "Power flag" (at {g(x)} {g(y)} 0)\n'
        f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))\n'
        f'\t\t(pin "1" (uuid "{uid()}"))\n'
        f'\t\t(instances\n'
        f'\t\t\t(project "{LIB_PROJECT}"\n'
        f'\t\t\t\t(path "/{root_uuid()}" (reference "#FLG0{n}") (unit 1))\n'
        f'\t\t\t)\n'
        f'\t\t)\n'
        f'\t)\n')


# ---------------------------------------------------------------------------
# parts registry (for BOM)
# ---------------------------------------------------------------------------

PARTS = []          # dicts: ref, value, fp, desc, in_bom
_PART_REFS = set()


def _register(ref, value, fp, desc, in_bom=True):
    assert ref not in _PART_REFS, f"duplicate ref {ref}"
    _PART_REFS.add(ref)
    PARTS.append({"ref": ref, "value": value, "fp": fp, "desc": desc,
                  "in_bom": in_bom})


NET_PINS = {}       # net name -> list of "REF.pin" (labels/rails/attaches)


def _net(net, where):
    if net is None:
        return
    NET_PINS.setdefault(net, []).append(where)


# ---------------------------------------------------------------------------
# pin stub direction from symbol-space pin angle (instance rot 0)
# ---------------------------------------------------------------------------
# pin angle -> stub direction (schematic coords, y down): the pin line
# runs from the connection point TOWARDS the body, so the stub continues
# in the opposite direction.
_STUB = {0: (-1, 0), 180: (1, 0), 270: (0, -1), 90: (0, 1)}


# ---------------------------------------------------------------------------
# two-pin passive / diode / LED placer
# ---------------------------------------------------------------------------

def p2p(lib, ref, value, fp, desc, x, y, rot, top_pin, bot_pin,
        top_att, bot_att, in_bom=True, ref_xy=None, val_xy=None):
    """Place a 2-pin part at (x, y) with rotation `rot` (0 or 270).

    rot 0  : pin1 (top_pin) at (x, y-3.81)  -> stub up to y-6.35
             pin2 (bot_pin) at (x, y+3.81)  -> stub down to y+6.35
    rot 270: same geometry (vertical orientation, pin1 top) — the library
             symbol defines which physical pin is 'top' via top_pin/bot_pin.
    """
    assert rot in (0, 90, 270), f"{ref}: use rot 0/90/270 only"
    out = []
    stub = 2.54
    ty, by = y - 3.81, y + 3.81          # pin connection points
    tty, tby = ty - stub, by + stub      # stub ends
    # body / connection stubs
    out.append(wire(x, ty, x, tty))
    out.append(wire(x, by, x, tby))
    # attachments at stub ends
    top_where = f"{ref}.{top_pin}"
    bot_where = f"{ref}.{bot_pin}"
    for att, pos, where in ((top_att, tty, top_where),
                            (bot_att, tby, bot_where)):
        kind = att[0]
        if kind == "P":
            out.append(rail(att[1], x, pos))
            _net(att[1], where)
        elif kind == "L":
            out.append(label(att[1], x, pos))
            _net(att[1], where)
        elif kind == "N":
            out.append(nc(x, pos))
        elif kind == "W":
            if len(att) > 1:      # bare stub meeting a labelled wire: only
                _net(att[1], where)  # register the net, emit nothing
        else:
            raise ValueError(att)

    # instance
    out.append(_symbol_instance(
        lib, ref, value, x, y, rot, 1, {top_pin: None, bot_pin: None},
        fp=fp, desc=desc, in_bom=in_bom,
        ref_xy=ref_xy or (x + 2.54, y - 1.27),
        val_xy=val_xy or (x + 2.54, y + 1.27)))
    _register(ref, value, fp, desc, in_bom)
    return "".join(out)


def R(ref, value, x, y, top, bot, rot=0):
    return p2p("Device:R", ref, value,
               "Resistor_SMD:R_0805_2012Metric", "Resistor SMD 0805",
               x, y, rot, "1", "2", top, bot)


def C(ref, value, x, y, top, bot, rot=0):
    return p2p("Device:C", ref, value,
               "Capacitor_SMD:C_0805_2012Metric", "Capacitor SMD 0805",
               x, y, rot, "1", "2", top, bot)


def DIO(ref, lib, value, fp, desc, x, y, top_pin, bot_pin, top, bot,
        rot=270, **kw):
    return p2p(lib, ref, value, fp, desc, x, y, rot, top_pin, bot_pin,
               top, bot, **kw)


def LED(ref, value, x, y, top, bot):
    return p2p("Device:LED", ref, value,
               "LED_SMD:LED_0805_2012Metric", "LED 0805",
               x, y, 270, "1", "2", top, bot)


# ---------------------------------------------------------------------------
# switch
# ---------------------------------------------------------------------------

def SW(ref, value, x, y, left_att, right_att):
    out = []
    lx, rx = x - 6.35, x + 6.35       # pin connection points
    lx2, rx2 = lx - 2.54, rx + 2.54   # stub ends
    out.append(wire(lx, y, lx2, y))
    out.append(wire(rx, y, rx2, y))
    lw, rw = f"{ref}.1", f"{ref}.2"
    if left_att[0] == "P":
        out.append(rail(left_att[1], lx2, y))
        _net(left_att[1], lw)
    elif left_att[0] == "L":
        out.append(label(left_att[1], lx2, y))
        _net(left_att[1], lw)
    elif left_att[0] != "W":
        raise ValueError(left_att)
    if right_att[0] == "P":
        out.append(rail(right_att[1], rx2, y))
        _net(right_att[1], rw)
    elif right_att[0] == "L":
        out.append(label(right_att[1], rx2, y))
        _net(right_att[1], rw)
    elif right_att[0] != "W":
        raise ValueError(right_att)
    out.append(_symbol_instance(
        "Switch:SW_Push", ref, value, x, y, 0, 1,
        {"1": None, "2": None},
        "Button_Switch_THT:SW_PUSH_6mm", "Push button, 6 mm THT", True))
    _register(ref, value, "Button_Switch_THT:SW_PUSH_6mm",
              "Push button, 6 mm THT", True)
    return "".join(out)


# ---------------------------------------------------------------------------
# test point
# ---------------------------------------------------------------------------

def TP(ref, net, x, y, direction):
    """TestPoint at (x, y); 2.54 stub in `direction` ('up'|'down');
    label at stub end (net must be a local label name, power rails
    included)."""
    assert direction in ("up", "down")
    dy = -2.54 if direction == "up" else 2.54
    out = [wire(x, y, x, y + dy), label(net, x, y + dy)]
    out.append(_symbol_instance(
        "Connector:TestPoint", ref, "TestPoint", x, y, 0, 1, {"1": None},
        "TestPoint:TestPoint_Pad_D1.5mm", "Test point", False))
    _register(ref, "TestPoint", "TestPoint:TestPoint_Pad_D1.5mm",
              "Test point", False)
    _net(net, f"{ref}.1")
    return "".join(out)


# ---------------------------------------------------------------------------
# multi-unit ICs
# ---------------------------------------------------------------------------

from eco_lib import IC_GEO, LIB_PROJECT  # noqa: E402


def ic_unit(lib_id, ref, unit, x, y, attach, ref_xy=None, val_xy=None,
            value=None, hide_value=False):
    """Place one unit of a multi-unit IC (rot 0).

    attach: dict pin -> spec. Stub (2.54) runs from the pin connection
    point in the pin's stub direction; label sits at the stub end, a rail
    sits at the stub end, "N" puts a no-connect directly on the pin.
    """
    geo = IC_GEO[lib_id][unit]
    assert set(attach.keys()) == set(geo.keys()), \
        f"{ref} unit {unit}: attach {sorted(attach)} != pins {sorted(geo)}"
    out = []
    stub = 2.54
    for pin, (sx, sy, ang) in geo.items():
        px, py = x + sx, y - sy           # pin connection point (rot 0)
        dx, dy_ = _STUB[ang]
        ex, ey = px + dx * stub, py + dy_ * stub
        spec = attach[pin]
        where = f"{ref}.{pin}"
        kind = spec[0]
        if kind == "P":
            out.append(wire(px, py, ex, ey))
            out.append(rail(spec[1], ex, ey))
            _net(spec[1], where)
        elif kind == "N":
            out.append(nc(px, py))
        elif kind == "W":
            out.append(wire(px, py, ex, ey))
        else:  # "L" label at stub end
            out.append(wire(px, py, ex, ey))
            out.append(label(spec[1], ex, ey))
            _net(spec[1], where)
    out.append(_symbol_instance(
        lib_id, ref, value or lib_id.split(":")[1], x, y, 0, unit, geo,
        None, None, True, ref_xy=ref_xy, val_xy=val_xy,
        hide_value=hide_value))
    return "".join(out)


# ---------------------------------------------------------------------------
# symbol instance renderer
# ---------------------------------------------------------------------------

# footprint / description lookup for ic_unit instances
IC_FP = {
    "QSSC:TLV9002": ("Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                     "TLV9002 dual RRIO op-amp"),
    "QSSC:74HC04": ("Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
                    "74HC04 hex inverter"),
    "QSSC:74HC86": ("Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
                    "74HC86 quad XOR"),
    "QSSC:74HC74": ("Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
                    "74HC74 dual D-FF race sampler"),
    "QSSC:ME6211": ("Package_TO_SOT_SMD:SOT-23-5",
                    "ME6211C33 LDO 3.3 V"),
    "QSSC:ESP32-S3-WROOM-1": ("Espressif:ESP32-S3-WROOM-1",
                              "ESP32-S3 module"),
}

_DATASHEET = {
    "QSSC:ESP32-S3-WROOM-1":
        "https://documentation.espressif.com/"
        "esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf",
}


def _symbol_instance(lib_id, ref, value, x, y, rot, unit, pins, fp, desc,
                     in_bom, ref_xy=None, val_xy=None, hide_value=False,
                     attach=None):
    """Emit a (symbol ...) instance block."""
    out = []
    a = out.append
    a(f'\t(symbol (lib_id "{lib_id}") (at {g(x)} {g(y)} {g(rot)}) '
      f'(unit {unit})')
    a(f'\t\t(exclude_from_sim no) (in_bom {"yes" if in_bom else "no"}) '
      f'(on_board yes) (dnp no)')
    a(f'\t\t(uuid "{uid()}")')
    if ref_xy is None:
        ref_xy = (x, y - 6.35)
    if val_xy is None:
        val_xy = (x, y + 6.35)
    a(f'\t\t(property "Reference" "{ref}" (at {g(ref_xy[0])} '
      f'{g(ref_xy[1])} 0)\n'
      f'\t\t\t(effects (font (size 1.27 1.27))))')
    vh = " (hide yes)" if hide_value else ""
    a(f'\t\t(property "Value" "{value}" (at {g(val_xy[0])} '
      f'{g(val_xy[1])} 0)\n'
      f'\t\t\t(effects (font (size 1.27 1.27)){vh}))')
    if fp is None:
        fp, desc = IC_FP[lib_id]
    a(f'\t\t(property "Footprint" "{fp}" (at {g(x)} {g(y)} 0)\n'
      f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))')
    ds = _DATASHEET.get(lib_id, "~")
    a(f'\t\t(property "Datasheet" "{ds}" (at {g(x)} {g(y)} 0)\n'
      f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))')
    a(f'\t\t(property "Description" "{desc}" (at {g(x)} {g(y)} 0)\n'
      f'\t\t\t(effects (font (size 1.27 1.27)) (hide yes)))')
    for pin in pins:
        a(f'\t\t(pin "{pin}" (uuid "{uid()}"))')
    a(f'\t\t(instances')
    a(f'\t\t\t(project "{LIB_PROJECT}"')
    a(f'\t\t\t\t(path "/{root_uuid()}" (reference "{ref}") (unit {unit}))')
    a(f'\t\t\t)')
    a(f'\t\t)')
    a(f'\t)')
    return "\n".join(out) + "\n"


# for ICs: register each full part once (call from generator after all units)
def register_ic(ref, lib_id, value):
    fp, desc = IC_FP[lib_id]
    _register(ref, value, fp, desc, True)
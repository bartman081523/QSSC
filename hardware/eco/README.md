# QSSC-ECO EntropyCore — Board (M2)

Minimal ESP32-compatible QRNG board, PCBWay-orderable, 2-layer FR4,
hand-solderable. Plan of record: `docs/eco/DESIGN.md` (gate register G1–G6).

## Schematic (M2a, done)

`kicad/eco_entropycore.kicad_sch` is **generated**, not hand-drawn:
`tools/gen_eco_sch.py` together with the `eco_*.py` modules emits the
KiCad-8-format A3 sheet with embedded `QSSC:` symbols, deterministic UUIDs,
the BOM (`BOM-eco.csv`, 29 rows) and the ERC severity settings. Regenerate
with:

```bash
cd hardware/eco/tools && python3 gen_eco_sch.py
```

Deliverables in `kicad/`: schematic, `netlist.kicad_net`, `eco_entropycore.pdf`
and `erc.json` — **0 errors / 0 warnings** (G6 ERC half, KiCad 10.0.6).

Two ERC checks are set to *ignore* in `eco_entropycore.kicad_pro`, with
justification:

- `lib_symbol_issues` — the symbols are embedded in the sheet by the
  generator (there is no installed `QSSC` library to diff against);
  correctness is instead enforced by the generator-side checks (every net
  ≥ 2 pins, pin-level netlist audit, no duplicate references).
- `footprint_link_issues` — footprints are provisional 0805/THT choices
  until the PCB layout (M2b) confirms them.

Connectivity is additionally self-checked at generation time: no label or
power-symbol pin may sit inside a wire (that silently merges nets) and every
wire endpoint / label anchor must lie on the 1.27 mm connection grid. The
pin-level netlist (`netlist.kicad_net`) was audited against the design:
every named net matches the intended node list (e.g. GND 48, 3V3 22,
VBUS 5, /USBDM, /USBDM2, /USBDP, /USBDP2, /CC1, /CC2), 47 connected nets +
30 deliberately unconnected pins.

## Board layout (60 × 45 mm, 2-layer, HASL) — M2b: 2-layer router ceiling

- ESP32-S3-WROOM-1 module (castellated pads, native USB-OTG — no UART bridge
  needed on the production board; the devkit's CH343 is a dev-only convenience).
- Analog noise zone with guard ring + split star ground:
  - S2: BZX55C5V1 reverse-biased, AC-coupled into TLV9002 half A (gain ×100)
  - S3: BPW34 + 525 nm LED into TLV9002 half B (TIA)
- S1: 74HC04D (one 3-inverter ring + one 5-inverter ring, XOR-mixed)
- USB-C power/data, 2× GPIO headers, boot/reset.

BOM target ≈ €9.50 (single quantity), PCB 5 pcs ≈ €8–15 → total ≈ €20–25.
Gate G6 (ERC/DRC 0/0, hand-solderable, Gerbers + CPL) must pass before
ordering — ERC half passed; DRC/Gerbers follow the PCB layout. A
fab-package snapshot (`kicad/gerbers/`: Gerbers, NPTH/PTH drills, drill
maps, `pos.csv`) is committed in this tree, regenerated from
`kicad/eco_entropycore.kicad_pcb` with `kicad-cli pcb export`.

Status: schematic done (M2a, incl. the simulation-driven change `R14` 1M0
and the U8 74HC74 sampler — see `sim/` and `docs/eco/SIMULATION.md`), PCB
layout done to the documented 2-layer router ceiling (M2b, router runs
37–41: 43/47 nets routed; open nets 3V3, ADC_S2, RING_A, S2AMP plus 2 GND
zone items = 37 unconnected; 11 silk/text-class DRC findings, no
electrical violations; fab package committed). Open: the PCBWay order and
the 4-layer-v0.2 recommendation (user decision). Firmware MVP runs on any
ESP32-S3 devkit in the meantime — see `firmware/eco/`.
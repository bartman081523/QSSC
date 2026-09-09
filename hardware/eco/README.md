# QSSC-ECO EntropyCore — Board (M2)

Minimal ESP32-compatible QRNG board, PCBWay-orderable, 2-layer FR4,
hand-solderable. Plan of record: `docs/eco/DESIGN.md` (gate register G1–G6).

## Planned layout (60 × 45 mm, 2-layer, HASL)

- ESP32-S3-WROOM-1 module (castellated pads, native USB-OTG — no UART bridge
  needed on the production board; the devkit's CH343 is a dev-only convenience).
- Analog noise zone with guard ring + split star ground:
  - S2: BZX55C5V1 reverse-biased, AC-coupled into TLV9002 half A (gain ×100)
  - S3: BPW34 + 525 nm LED into TLV9002 half B (TIA)
- S1: 74HC04D (one 3-inverter ring + one 5-inverter ring, XOR-mixed)
- USB-C power/data, 2× GPIO headers, boot/reset.

BOM target ≈ €9.50 (single quantity), PCB 5 pcs ≈ €8–15 → total ≈ €20–25.
Gate G6 (DRC/ERC 0/0, hand-solderable, Gerbers + CPL) must pass before ordering.

Status: schematic/Layout pending (M2). Firmware MVP runs on any ESP32-S3
devkit in the meantime — see `firmware/eco/`.
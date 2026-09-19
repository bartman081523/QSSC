# QSSC-ECO EntropyCore — Design & Gate Register

Safe-path QRNG prototype (no NV diamond, no FPGA). Independent development
line beside the upstream Artix/AD7616 path, carried on the `hardware/eco`
branch of the main repository; the audit semantics of the upstream
`READ_RNG` chain (PR #53/#54) are carried over by construction. Plan of
record: plan `qssc-fork-eco-qrng` (2026-09-09, written during the
fork-pivot era — the tree now lives on the `hardware/eco` branch),
Denkmodus SciMind4SystemicRigorMind.

## Status (M1 complete, M2a schematic + sim complete, M2b layout at the 2-layer ceiling — 2026-09-19)

| Item | State |
|------|-------|
| M0 scaffold (`firmware/eco/`, `hardware/eco/`, `docs/eco/`) | done |
| M1 firmware MVP on ESP32-S3 devkit (S4-only) | **done, verified on hardware** |
| M2a KiCad schematic + ERC | **done — 0 errors / 0 warnings** (see below) |
| M2a pre-bring-up simulation suite | **done — finding F1 folded back into the schematic; cross-engine legs V1/V2 (iverilog) + V3 (qucsator) done** (see `SIMULATION.md`) |
| M2b PCB layout, DRC, Gerbers + PCBWay order | **layout at the documented 2-layer router ceiling** — 43/47 nets routed (router runs 37–41); open nets 3V3, ADC_S2, RING_A, S2AMP plus 2 GND zone items = 37 unconnected items, the recorded ceiling class; 11 silk/text-class findings, no electrical violations; fab package committed (`kicad/gerbers/`); PCBWay order + 4-layer-v0.2 recommendation open (user decision) |
| M3 bring-up characterization (G1, G4) | open |
| M4 audit/API parity + full G3 | open |
| M5 ququint monitor + research demo | open |

### M2a schematic (generated, ERC 0/0)

`hardware/eco/kicad/eco_entropycore.kicad_sch` is emitted by
`hardware/eco/tools/gen_eco_sch.py` (+ `eco_*.py` modules): KiCad-8-format
A3 sheet, embedded `QSSC:` symbols with datasheet-verified pinouts, 73
placed refs (29 BOM rows / 66 parts; the rest are test points) after the
F2 DFF addition, 47 connected nets + 30 deliberately unconnected pins.
ERC (KiCad 10.0.6): **0 errors, 0 warnings** — `erc.json` in the same
directory.

Corrections folded into the generated design (each verified against the
part datasheet before the ERC run): D3 anode to the 3V3 rail / cathode to
M1 (trough clamp of the rail-clamped charge pump), R8 = 1k between VPUMP
and ZN (zener bias feed from the charge-pump rail), R4 = IO45 pull-down
(boot-strap polarity), and the LED orientation fix (anode top for
D5/D6/D7, cathode to GND), plus the F2-decision U8 74HC74 race-window
sampler (RING_A → 1D, RING_B → 1CLK, 1Q → DFF_Q → IO21, decoupled by
C21; 2026-09-11, see `SIMULATION.md`). Footprints are provisional until
the layout is done.

ERC severities `lib_symbol_issues` / `footprint_link_issues` are set to
*ignore* in `eco_entropycore.kicad_pro` — justified: symbols are generated
and embedded (no external QSSC lib to diff against; the generator's own
net/geometry checks take that role), and footprints are provisional until
the layout. Generation-time self-checks: every net ≥ 2 pins, no duplicate
references, no label/power pin inside a wire, all connection points on the
1.27 mm grid.

### Pre-bring-up simulation (before M2b)

`hardware/eco/sim/` simulates power budget, charge pump (ngspice), and all
three analog sources *before* any layout spend. One schematic change came
out of it and was folded back into the generator: **R14 240k → 1M0** (S3
stage-2 gain ×24 → ×100: the ×24 signal sat below the ADC noise floor).
The charge pump passes as drawn (C17 = 100 nF) — the earlier
"ratchet-limited" verdict was a simulation artifact (v1 deck with the
zener D1 wired forward), not a design defect; the pump is additionally
cross-engine validated against qucsator_rf 1.0.7 (7/7 configs, V3).
Full findings F1–F4, the S1 entropy re-scope (F2) and its decision
(U8 74HC74 adopted 2026-09-11), in `docs/eco/SIMULATION.md`.

### M1 verification (ESP32-S3 devkit, CH343 @ /dev/ttyACM1, 115200)

- Build: platform espressif32, board `esp32-s3-devkitc-1`, RAM 7.9 %, Flash 8.6 %.
- **G2 on-device PASS**: `SELFTEST` → `ff=REJECT(a=HEALTH_REP) 00=REJECT(a=HEALTH_REP) 55=REJECT(a=HEALTH_LAG1) pass=1`.
- **G5 preview PASS**: `RNG 4096` → footer `raw=196480 kept=32768`, kept/raw = 0.1668 ≤ 0.5.
- G3 preview: monobit p1 = 0.5034 (z = 1.25), nibble χ² = 10.0 (df = 15) — both ok.
- Consistency check: raw/kept = 6.0 matches theory (VN yield 0.25, conditioner 48→32).
- Reproduce: `python firmware/eco/tools/eco_smoke.py --port /dev/ttyACM1`.

## Architecture

```
source (S1/S2/S3 analog, S4 internal) -> raw bits
   -> RawHealth (continuous health tests, fail-closed)
   -> VonNeumann (first-bit semantics, = qssc.crypto.von_neumann_extract)
   -> Conditioner (SHA-256, 48 bytes in -> 32 bytes out)
   -> audit footer " <raw> <kept> 0" + UART protocol
```

- Audit invariant carried over from PR #54: **kept ≤ raw/2** by construction
  (VN emits ≤ 1 bit per 2 raw bits; conditioner compresses 2:3, so kept ≤ raw/3).
- Fail-closed: any health alarm → `ERR HEALTH_<KIND>` and the pipeline is
  reset; no partial output, no silent retry, no hang (#53/#54 semantics).

## Sources

| Source | Physics | Hardware | State |
|--------|---------|----------|-------|
| S1 ring-oscillator jitter | thermal noise → phase jitter of two incommensurate rings | 2× 74HC04 | M2 board (⚠ PCNT-LSB entropy is jitter-limited, see honesty register) |
| S2 Zener avalanche | tunneling-seeded impact ionization (BZX55C5V1 + TLV9002 ×100) | analog | M2 board |
| S3 shot-noise photodiode | photon arrival statistics (**quantum-origin**, √I self-test = G4) | BPW34 + LED + TIA | M2 board |
| S4 internal TRNG (M1) | Espressif hardware RNG; `bootloader_random_enable()` adds ADC/SAR entropy so `esp_random()` is true-random without WiFi/BT | on-chip | **active** |

S4 honesty note: documented FALLBACK (plan §2.1) — bring-up source only,
never the production source. This firmware never enables WiFi/BT (the
bootloader-random entropy guarantee stays valid only in that regime).

## Health-gate constants (fixed before bring-up — Anti-Sharpshooter)

| Test | Window | Cutoff | Provenance |
|------|--------|--------|------------|
| Repetition count | 1 bit | run ≥ 21 | SP 800-90B §4.4.1, α = 2⁻²⁰ |
| Adaptive proportion | 32768 bits | ones > 16837 | 800-90B §4.4.2 (binary), one-sided z = 5.0 normal approx — slightly stricter than the table; re-check at G1 |
| Lag-1 agreement | 4096 bits | alarm outside [1920, 2176] | supplementary, **two-sided** (catches sticky AND alternating sources); re-scope to advisory at S2/S3 bring-up if a measured analog source shows oversampling correlation below τ (G1) |
| Bias estimate | 8192 bits | reporting only | p1 in `HEALTH` output |

Rejection evidence (G2, on-device): 0xFF and 0x00 streams trip the repetition
test at 21 bits; the alternating 0x55 stream passes repetition and proportion
but trips the two-sided lag-1 test at 4096 bits. A repetition+proportion-only
gate would have let the alternating stream through — this is why the lag-1
test exists here.

## Conditioner

SHA-256 (mbedtls, bundled with the Arduino core), 48 debiased bytes in →
32 bytes out. 2:3 compression keeps the chain an entropy *source* (a 32→32
"conditioner" would be a bijection and gain nothing).

## Serial protocol (M1 dev protocol; READ_RNG API parity in M4)

| Command | Reply |
|---------|-------|
| `ID` | `QSSC-ECO v0.1 s1=off s2=off s3=off s4=on vn=first-bit cond=sha256-48to32` |
| `RNG <n>` (1..4096) | uppercase hex line + footer `" <raw> <kept> 0"` (raw = source bits fed, kept = n·8, rate host-derived) or `ERR HEALTH_<KIND>` |
| `HEALTH` | alarm counters + p1 |
| `STAT` | uptime + request counters |
| `SELFTEST` | G2 verdicts for 0xFF / 0x00 / 0x55 + `pass=0/1` |
| `HELP` | command list |

## Gate register

| Gate | Kriterion | State |
|------|-----------|-------|
| G1 | source characterization (p1, τ, min-entropy) per source, documented | open (M3) |
| G2 | injected 0xFF/0x00/0x55 streams all rejected | **PASS on-device** (M1) |
| G3 | ≥ 1 Mbit conditioned output passes monobit/runs/autocorrelation/Maurer + χ² | preview-level stats ok (M1); full suite open (M4) |
| G4 | S3 noise-vs-current exponent 0.5 ± 0.1 | open (M3); sim: with R14 1M0 the shot term carries 0.88 of the output variance at nominal coupling — measurable |
| G5 | kept ≤ raw/2 checkable from the reply | **PASS on-device** (M1) |
| G6 | KiCad DRC/ERC 0/0, BOM ≤ €15, hand-solderable, Gerbers+CPL | **ERC 0/0 done** (M2a); DRC: no electrical violations, 11 silk/text findings, 37 unconnected items = documented 2-layer ceiling (M2b, fab package committed); PCBWay order open, BOM ≈ €9.50 |

## Honesty register (what this is NOT)

- No NV-diamond QRNG: NV centres are magnetometers (ODMR); the upstream QRNG
  chain is dark-channel ADC noise (§15E) and this fork does not claim
  vacuum-fluctuation or quantum-origin randomness for S1/S2/S4.
- The only quantum-origin path is S3 (shot noise) — and its "quantum-grade"
  claim is CONDITIONAL on gate G4 passing. Without G4, the board is a
  physical TRNG, not a quantum RNG. The claim follows the measurement,
  never the reverse.
- S1 as drawn (PCNT count-LSB of the ring-XOR) carries O(1–100 bit/s) of
  real entropy (thermal phase diffusion), not the planned ≥ 100 kbit/s
  (simulation finding F2). Its deterministic beat *looks* random in weak
  tests with ≈ 0 min-entropy; S1 must not be credited beyond the measured
  figure — the DFF sampler decision was taken and adopted (U8 74HC74,
  2026-09-11, `SIMULATION.md` F2), but per-race independence beyond
  gate-level lag-1 is unmeasured until G1.
- S2's zener share of the noise is a G1 measurement, not a construction
  guarantee: if the BZX55C5V1 runs quiet, the R11 1M Johnson term alone
  already fills the channel (simulation finding F4) — the board would then
  be a thermal TRNG on that path, not an avalanche RNG.
- The ququint (GF(5)) layer planned for M5 is a monitoring/research add-on,
  never the cryptographic conditioner.
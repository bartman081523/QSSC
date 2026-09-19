# QSSC-ECO — pre-bring-up simulation suite

Physics + electronics simulation of the generated schematic, run **before**
any PCB layout or board order (bridge between M2a and M2b). Each module
standalone-runs and writes its own JSON; `run_all.py` runs everything and
aggregates `sim_results.json` with the consolidated design-findings list.

```bash
cd hardware/eco/sim
python3 run_all.py          # full suite incl. ngspice (~20-30 min)
python3 run_all.py --fast   # re-aggregate from the existing JSONs
```

| Module | Tool | What it tests |
|--------|------|---------------|
| `sim_power.py` | analytic | 3V3 budget, ME6211 dropout headroom, USB-C 500 mA contract, EN RC, boot straps |
| `sim_pump.py`  | ngspice transient | charge pump + zener bias: VPUMP, I_z, ripple, peak currents; C17 sweep |
| `sim_s1.py`    | analytic Monte-Carlo | ring-XOR phase diffusion → PCNT count-LSB min-entropy vs gate time |
| `sim_s2.py`    | numpy frequency-domain | zener-avalanche noise budget ×101 chain, bit rates; zener-PSD sweep |
| `sim_s3.py`    | numpy frequency-domain | BPW34 shot noise through TIA ×100 chain, LED-PD coupling sweep, G4 exponent model |

Shared constants with provenance grades: `eco_sim_const.py`
(**A** exact physics / **B** datasheet / **C** literature or design
assumption — Grade-C items are swept, and G1 replaces them with
measurements at M3).

## How to read the results

`all_pass` in the JSONs means *the model passed its self-consistency
checks*, not "board is good". The actionable output is the
**design-findings** list in `sim_results.json`:

- **F1 (applied)** — S3 stage-2 gain ×24 → ×100 (`R14` 240k → 1M0): the old
  gain left the signal below the ESP32-S3 ADC noise floor.
- **F2 (decision before M3)** — S1 as drawn (PCNT count-LSB) is
  jitter-limited to O(1–100 bit/s), not the planned ≥ 100 kbit/s: either add
  a 74HC74 DFF sampler (new part) or re-scope the S1 claim.
- **F3 (no change)** — the charge pump passes as drawn (C17 = 100 nF:
  VPUMP 5.83 V, I_z 0.71 mA at RING_B, ripple < 10 µV); the first run's
  "ratchet-limited" verdict was a deck bug (D1 wired forward), fixed in
  v2. The sweep shows larger C17 gives *more* zener current.
- **F4 (no change)** — S2's zener share must be *measured* at G1; the R11
  1M Johnson term alone already fills the channel if the zener runs quiet.

Everything in the JSONs is reproducible from the committed scripts; the
ngspice decks are regenerated per run (nothing hand-edited).